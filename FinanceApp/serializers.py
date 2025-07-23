import asyncio
import json
import logging
import uuid
from json import JSONDecodeError
from typing import Optional, Any

import httpx
import redis
from django.db.models import Q
from django.forms.models import model_to_dict
from django.utils import timezone
from rest_framework import serializers

from MainApp.models import Currencies, Way
from MerchantApp.models import MerchantContracts
from TraderApp.integrations import ORDER_DATA
from TraderApp.integrations.bnpay import BNPay
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.fireex import Fireex
from TraderApp.integrations.goldenpay import GoldenPay
from TraderApp.integrations.pandapay import PandaPay
from TraderApp.integrations.payup import PayUp
from TraderApp.integrations.sweets import Sweets
from TraderApp.integrations.xpayments import XPayments
from TraderApp.integrations.paymatrix import Paymatrix
from TraderApp.models import Trader, TraderContract, TraderContractRange, TraderDetails
from config.settings import REDIS_CASCADE_DB, REDIS_HOST, REDIS_PORT
from utils.calculate import CalcCourse

from .models import Orders
from .tasks import run_check_status
from .utils.order_payment_utils import order_deadlines, get_ps_id

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_CASCADE_DB)
logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


class OrdersSerializer(serializers.Serializer):
    currency = serializers.CharField(required=False, write_only=True, allow_blank=False)
    merchant = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    way = serializers.CharField(required=False, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    operation = serializers.CharField(required=False, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)

    def create(self, validated_data):
        start = timezone.now()
        currency = validated_data.get("currency", "RUB")
        way_str = validated_data.get("way")
        operation = validated_data.get("operation", "Пополнение")
        sum_value = validated_data.get("sum")
        merchant = validated_data.get("merchant")
        invid = validated_data.get("invid")

        txn_logger.info(f"Creating order: Создаем заявку {invid}")
        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant, merchant__is_active=True)
        match merchant_contracts.count():
            case 0:
                txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                raise serializers.ValidationError("Контракт мерчанта не найден")
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                way_obj = Way.objects.filter(code=way_str).first()
                merchant_contract = merchant_contracts.filter(Q(asset__code=currency) & Q(ways__in=[way_obj])).first()
                if not merchant_contract:
                    txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                    raise serializers.ValidationError("Контракт мерчанта не найден")
        incoming_amount = float(sum_value)
        if merchant_contract.min_amount > incoming_amount > merchant_contract.max_amount:
            txn_logger.info("Create order failed: Заявка не подзодит под условия контракта", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Заявка не подзодит под условия контракта")
        ways_qs = merchant_contract.ways.all()
        ways_qs = ways_qs if not way_str else ways_qs.filter(code=way_str)
        ranges = (
            TraderContractRange.objects.select_related("contract__trader")
            .prefetch_related("contract__ways")
            .filter(
                contract__asset=merchant_contract.asset,
                min_limit__lte=incoming_amount,
                max_limit__gte=incoming_amount,
                contract__trader__is_active=True,
                contract__trader__stopped=False,
                contract__ways__in=ways_qs,
            )
            .distinct()
            .order_by("fee")
        )
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных трейдеров по лимитам", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Нет доступных трейдеров по лимитам")
        order = get_best_requisite(merchant_contract, incoming_amount, ranges, start, way_in=way_str)
        order.invid = invid
        order.ps_id = order.id if order.ps_id is None else order.ps_id
        order.save()
        order.pending()
        order_deadlines(order)
        run_check_status(order)
        order.trader.balance_control()
        txn_logger.info(f"Creating order: Заявка {invid} создана, присвоен номер {order.id}", extra={"start_time": start, "merchant": merchant})
        return order

    @staticmethod
    def _is_valid_contract(contract, currency, bank, operation, start):
        """
        Проверяет, соответствует ли контракт заданной валюте и банку в зависимости от операции.
        """
        if operation == "Пополнение":
            valid_currency = contract.direction.give_away.asset.code == currency or contract.direction.receive.asset.code == "USDT"
            valid_bank = contract.direction.give_away.bank.code == bank
        elif operation == "Вывод":
            valid_currency = contract.direction.receive.asset.code == currency or contract.direction.give_away.asset.code == "USDT"
            valid_bank = contract.direction.receive.bank.code == bank
        else:
            txn_logger.info("Create order failed: Неподдерживаемая операция", extra={"start_time": start})
            raise serializers.ValidationError("Неподдерживаемая операция")
        return valid_currency and valid_bank


def _cleanup_old_events(trader: str, window_seconds=3600) -> None:
    """
    Удаляем из множеств события старше WINDOW_SECONDS
    """
    now = timezone.now().timestamp()
    cutoff = now - window_seconds
    redis_client.zremrangebyscore(f"trader:{trader}:success", 0, cutoff)
    redis_client.zremrangebyscore(f"trader:{trader}:failure", 0, cutoff)


def record_success(trader: str, member: str) -> None:
    """
    Записываем событие успеха для трейдера в Redis
    """
    redis_client.zadd(f"trader:{trader}:success", {member: timezone.now().timestamp()})


def record_failure(trader: str, member: str) -> None:
    """
    Записываем событие неуспеха для трейдера в Redis
    """
    redis_client.zadd(f"trader:{trader}:failure", {member: timezone.now().timestamp()})


def get_priority(trader: str) -> float:
    """
    Получаем приоритет (разницу успехов и неуспехов) за последний час
    """
    _cleanup_old_events(trader)
    succ = redis_client.zcard(f"trader:{trader}:success")
    fail = redis_client.zcard(f"trader:{trader}:failure")
    if succ + fail == 0:
        return 1
    elif succ == 0 and fail > 0:
        return 0
    else:
        return (succ / (succ + fail)) - 0.001


async def _fetch(
    client: httpx.AsyncClient, endpoint: str, payload: dict, trader_title: str, headers: dict
) -> tuple[bool, Optional[dict], Optional[dict]]:
    """
    Асинхронный HTTP POST запрос.
    Возвращает (success, data, error_info).
    """
    try:
        logger.debug(f"[{trader_title}] POST {endpoint} {payload}")
        resp = await client.post(endpoint, content=json.dumps(payload).encode("utf-8"), timeout=2.0, headers=headers, follow_redirects=True)
        resp.raise_for_status()
        return True, resp.json(), None
    except httpx.HTTPStatusError as e:
        body = e.response.text
        logger.warning(f"[{trader_title}] статус {e.response.status_code}, тело: {body!r}")
        # return False, None, {"status": e.response.status_code, "body": body}
    except httpx.ReadTimeout as e:
        logger.error(f"[{trader_title}] таймаут чтения ({e}) при запросе к {endpoint}")
        return False, None, {"exception": "read_timeout", "detail": str(e)}
    except httpx.ConnectTimeout as e:
        logger.error(f"[{trader_title}] таймаут соединения ({e}) при попытке подключиться к {endpoint}")
        return False, None, {"exception": "connect_timeout", "detail": str(e)}
    except httpx.RequestError:
        logger.exception(f"[{trader_title}] ошибка сети при запросе к {endpoint}")
        return False, None, {"exception": "network_error"}
    # except Exception as e:
    #     logger.warning(f"[{trader_title}] ошибка: {e}")
    #     return False, None, {"exception": str(e)}
    try:
        data = resp.json()
    except JSONDecodeError as jde:
        text = resp.text
        logger.error(f"[{trader_title}] некорректный JSON ({jde}): {text!r}")
        return False, None, {"exception": "invalid_json", "body": text}
    logger.info(f"[{trader_title}], статус {resp.status_code}")
    return True, data, None


def fetch(endpoint: str, payload: dict, trader_title: str, headers: Optional[dict] = None) -> tuple[bool, Optional[dict], Optional[dict]]:
    """
    Синхронная обёртка для _fetch.
    """
    if not headers:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
    return asyncio.run(_fetch(httpx.AsyncClient(), endpoint, payload, trader_title, headers))


def get_best_requisite(m_contract: MerchantContracts, incoming_amount, ranges, start, og_amount=0, way_in=None) -> Orders:
    fake_order = Orders(
        id=uuid.uuid4(),
        direction=m_contract.direction,
        merchant=m_contract.merchant,
        incoming_amount=incoming_amount,
        og_amount=og_amount,
        country=m_contract.direction.give_away.bank.country,
    )
    tasks = []
    trader_set = set()
    for r in ranges:
        way_codes = [way_in] if way_in else [w.get("code") for w in m_contract.ways.values("code")]
        for code in way_codes:
            headers, payload = gen_payload(r.contract.trader, fake_order, code)
            tasks.append((str(r.id), r.contract.trader, headers, payload))
            trader_set.add(r.contract.trader.title)
    priority_map = {title: get_priority(title) for title in trader_set}
    logger.info(f"Приоритеты трейдеров: {priority_map}")
    tasks.sort(key=lambda t: priority_map.get(t[1].title, 0), reverse=True)
    results = []
    for range_id, trader_obj, headers, payload in tasks:
        success, data, error = fetch(trader_obj.address_received, payload, trader_obj.title, headers)
        if not success:
            record_failure(trader_obj.title, str(fake_order.id))
            continue
        trader_handler = ORDER_DATA.get(trader_obj.title)
        trader_order_data = trader_handler(data)
        if not trader_order_data.is_valid():
            txn_logger.warning(f"Реквизиты от {trader_obj.title} не получены: {trader_order_data.raw}", extra={"start_time": start})
            record_failure(trader_obj.title, str(fake_order.id))
            continue
        card = trader_order_data.requisite_card()
        phone = trader_order_data.requisite_phone()
        fio = trader_order_data.requisite_fio()
        # account = trader_order_data   # TODO раскоментить для банковских счетов
        # bank_id_code = trader_order_data
        update_status_url = trader_order_data.status_url()
        method_requisite = trader_order_data.payment_method()
        bank_requisite = trader_order_data.bank()
        record_success(trader_obj.title, str(fake_order.id))
        if not bank_requisite:
            txn_logger.warning(f"От платежки {trader_obj.title} банк не удалось получить: {trader_order_data.raw}", extra={"start_time": start})
            record_failure(trader_obj.title, str(fake_order.id))
            continue
        current_range = next((x for x in ranges if str(x.id) == range_id), None)
        tc = current_range.contract
        currency = Currencies.objects.filter(asset=tc.direction.give_away.asset, bank__code=bank_requisite).first()
        if not currency:
            txn_logger.warning(f"Currencies not found: asset {tc.direction.give_away.asset}, bank {bank_requisite}", extra={"start_time": start})
            record_failure(trader_obj.title, str(fake_order.id))
            continue
        conditions = Q()
        if card:
            conditions &= Q(card_number=card)
        if phone:
            conditions &= Q(phone_number=phone)
        existing = TraderDetails.objects.filter(trader=trader_obj, currency=currency).filter(conditions).first() if conditions else None
        if existing:
            if not existing.is_details_active:
                txn_logger.warning(f"Реквизиты {existing.id} отключены, ищем следующие", extra={"start_time": start})
                record_failure(trader_obj.title, str(fake_order.id))
                continue
            td = existing
        else:
            td = TraderDetails.objects.create(
                trader=trader_obj,
                currency=currency,
                card_number=card,
                fio=fio,
                phone_number=phone,
                is_details_active=True,
            )
        results.append((current_range, td, update_status_url, method_requisite))
        break
    if not results:
        if og_amount == 0 and m_contract.amount_up:
            txn_logger.info(
                f"Retry get_best_requisite: initial amount {incoming_amount} failed, retry with {incoming_amount + 1}", extra={"start_time": start}
            )
            return get_best_requisite(m_contract, incoming_amount + 1, ranges, start, og_amount=incoming_amount, way_in=way_in)
        txn_logger.info(
            f"Create order failed: Не удалось получить реквизиты (og_amount={og_amount}, last_amount={incoming_amount})", extra={"start_time": start}
        )
        raise serializers.ValidationError(f"Не удалось получить реквизиты (og_amount={og_amount}, last_amount={incoming_amount})")
    best_range, best_td, check_status_url, way = results[0]

    agent_merch_fee_percent = getattr(m_contract.agent_contract, "fee", 0)
    trader_contract = TraderContract.objects.filter(trader=best_td.trader).select_related("agent_contract").first()
    if trader_contract and trader_contract.agent_contract:
        agent_trader_fee_percent = getattr(trader_contract.agent_contract, "fee", 0)
    else:
        agent_trader_fee_percent = 0

    calc_data_fee = CalcCourse().get_all_fee(
        m_contract.direction,
        incoming_amount,
        m_contract.stock_market,
        m_contract.fee,
        best_range.fee,
        agent_merch_fee_percent,
        agent_trader_fee_percent,
    )
    way = Way.objects.get(code=way)
    fake_order.check_status_url = check_status_url
    fake_order.ps_id = get_ps_id(check_status_url, best_td.trader)
    fake_order.way = way
    fake_order.requisite = best_td
    fake_order.trader = best_td.trader
    fake_order.outgoing_amount = calc_data_fee["outgoing"]
    fake_order.rate = calc_data_fee["sm_course"]
    fake_order.stock_market = m_contract.stock_market
    fake_order.commission = calc_data_fee["abs_fee"]
    fake_order.commission_trader = calc_data_fee["trader_fee"]
    fake_order.commission_merchant_agent = calc_data_fee["agent_merch_fee"]
    fake_order.commission_trader_agent = calc_data_fee["agent_trader_fee"]
    fake_order.merchant_agent = getattr(m_contract.agent_contract, "agent", None)
    fake_order.trader_agent = trader_contract.agent_contract.agent if trader_contract and trader_contract.agent_contract else None
    fake_order.commission_owner = calc_data_fee["owner_fee"]
    fake_order.merchant_deadline = m_contract.sla
    fake_order.trader_deadline = m_contract.lifetime_order
    return fake_order


def gen_payload(trader: Trader, order: Orders, way):
    """Возвращает (headers, payload)"""
    match trader.title:
        case "XPayments":
            return {}, XPayments().create_order(order, way)
        case "Cryptopoly":
            return Cryptopoly().create_order(order, trader, way)
        case "PayUp":
            return PayUp().create_order(order, way)
        case "Sweets":
            return Sweets().create_order(order, way)
        case "GoldenPay":
            return GoldenPay().create_order(order, way)
        case "PandaPay":
            return PandaPay().create_order(order, way)
        case "Fireex":
            return {}, Fireex().create_order(order, way)
        case "BNPay":
            return BNPay().create_order(order, way)
        case "Paymatrix":
            return Paymatrix().create_order(order, way)
        case _:
            return {}, {"currency": order.direction.give_away.code}


class BasicOrdersSerializer(serializers.Serializer):
    contract = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)
    way = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)
    screenshot = serializers.ImageField(required=False, write_only=True)

    id = serializers.IntegerField(read_only=True)

    def create(self, validated_data) -> Orders:
        start = timezone.now()
        contract_id = validated_data.get("contract")
        incoming_amount = float(validated_data.get("sum"))
        invid = validated_data.get("invid")
        way_str = validated_data.get("way")

        txn_logger.info(f"Creating order: Создаем заявку {invid}")
        merchant_contracts = MerchantContracts.objects.filter(id=contract_id, merchant__is_active=True)
        match merchant_contracts.count():
            case 0:
                txn_logger.info(f"Create order failed: Контракт мерчанта {contract_id} не найден", extra={"start_time": start})
                raise serializers.ValidationError("Контракт мерчанта не найден")
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                txn_logger.info(f"Create order failed: Контракт мерчанта {contract_id} не найден", extra={"start_time": start})
                raise serializers.ValidationError("Контракт мерчанта не найден")
        if merchant_contract.min_amount > incoming_amount > merchant_contract.max_amount:
            txn_logger.info(
                f"Create order failed: Заявка {invid} не подходит под условия контракта",
                extra={"start_time": start, "merchant": merchant_contract.merchant.id},
            )
            raise serializers.ValidationError("Заявка не подходит под условия контракта")
        ways_qs = merchant_contract.ways.all()
        ways_qs = ways_qs if not way_str else ways_qs.filter(code=way_str)
        ranges = (
            TraderContractRange.objects.select_related("contract__trader")
            .prefetch_related("contract__ways")
            .filter(
                contract__asset=merchant_contract.asset,
                min_limit__lte=incoming_amount,
                max_limit__gte=incoming_amount,
                contract__trader__is_active=True,
                contract__trader__stopped=False,
                contract__ways__in=ways_qs,
            )
            .distinct()
            .order_by("fee")
        )
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных платежек по условию контракта", extra={"start_time": start})
            raise serializers.ValidationError("Нет доступных платежек по лимитам")
        order = get_best_requisite(merchant_contract, incoming_amount, ranges, start, way_in=way_str)
        order.invid = invid
        order.ps_id = order.id if order.ps_id is None else order.ps_id
        order.save()
        order.pending()
        order_deadlines(order)
        run_check_status(order)
        order.trader.balance_control()
        txn_logger.info(
            f"Creating order: Заявка {invid} создана, присвоен номер {order.id}",
            extra={"start_time": start, "merchant": merchant_contract.merchant.id},
        )
        return order

    def to_representation(self, instance: Orders):
        """
        Этот метод отвечает за то, что вернётся клиенту в serializer.data.
        Здесь мы «модель в словарь» прокидываем в тот же самый формат,
        который раньше формировали вручную.
        """
        data = model_to_dict(
            instance,
            fields=[
                "id",
                "incoming_amount",
                "status",
                "rate",
                "invid",
                "card",
                "created_at",
            ],
        )
        data["currency"] = instance.direction.give_away.code
        data["requisite"] = model_to_dict(instance.requisite, fields=["card_number", "phone_number", "fio"])
        data["country"] = instance.country.code
        data["stock_market"] = instance.stock_market.name
        return data


class OrderScreenshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Orders
        fields = ["screenshot"]
