import asyncio
import json
import logging
import uuid

import httpx
from asgiref.sync import async_to_sync
from django.db.models import Q
from django.forms.models import model_to_dict
from django.utils import timezone
from rest_framework import serializers

from MainApp.models import Currencies, Way
from MerchantApp.models import MerchantContracts
from TraderApp.integrations import ORDER_DATA
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.goldenpay import GoldenPay
from TraderApp.integrations.payup import PayUp
from TraderApp.integrations.sweets import Sweets
from TraderApp.integrations.xpayments import XPayments
from TraderApp.models import Trader, TraderContractRange, TraderDetails
from utils.calculate import CalcCourse

from .models import Orders
from .tasks import run_check_status
from .utils import order_deadlines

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
        way = validated_data.get("way")
        operation = validated_data.get("operation", "Пополнение")
        sum_value = validated_data.get("sum")
        merchant = validated_data.get("merchant")
        invid = validated_data.get("invid")

        txn_logger.info(f"Creating order: Создаем заявку {invid}")
        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant)
        match merchant_contracts.count():
            case 0:
                txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                raise serializers.ValidationError("Контракт мерчанта не найден")
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                way_obj = Way.objects.filter(code=way).first()
                merchant_contract = merchant_contracts.filter(Q(asset__code=currency) & Q(ways__in=[way_obj])).first()
                if not merchant_contract:
                    txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                    raise serializers.ValidationError("Контракт мерчанта не найден")
        incoming_amount = float(sum_value)
        if merchant_contract.min_amount > incoming_amount > merchant_contract.max_amount:
            txn_logger.info("Create order failed: Заявка не подзодит под условия контракта", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Заявка не подзодит под условия контракта")
        ways_qs = merchant_contract.ways.all()
        ways_qs = ways_qs if not way else ways_qs.filter(code=way)
        ranges = (
            TraderContractRange.objects.select_related("contract__trader")
            .prefetch_related("contract__ways")
            .filter(
                contract__asset=merchant_contract.asset,
                min_limit__lte=incoming_amount,
                max_limit__gte=incoming_amount,
                contract__trader__is_active=True,
                contract__ways__in=ways_qs,
            )
            .distinct()
            .order_by("fee")
        )
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных трейдеров по лимитам", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Нет доступных трейдеров по лимитам")
        order = get_best_requisite(merchant_contract, incoming_amount, ranges, start, way_in=way)
        order.invid = invid
        order.pending()
        order_deadlines(order)
        run_check_status(order)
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


async def fetch(client: httpx.AsyncClient, endpoint: str, payload: dict, trader_title: str, headers: dict = None) -> dict or None:
    """
    Асинхронно отправляет HTTP POST запрос к платежке/провайдеру.
    При успешном ответе возвращает данные в формате JSON,
    при ошибке или таймауте — None.
    """
    if not headers:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
    try:
        # response = await client.post(endpoint, json=payload, timeout=10, headers=headers)
        response = await client.post(endpoint, content=json.dumps(payload).encode("utf-8"), timeout=10, headers=headers)
        response.raise_for_status()
        logger.info(f"Запрос платежке/провайдеру {trader_title} отправлен успешно, статус: {response.status_code}, ответ: {response.text}")
    except httpx.RequestError as e:
        logger.warning(f"Ошибка при отправке запроса платежке/провайдеру {trader_title} по адресу {endpoint}: {e}")
        return None
    else:
        return response.json()


async def query_trader_requisites(tasks):
    """
    Асинхронно шлёт HTTP-запросы к платежкам/провайдерам.
    Возвращает список кортежей (range_id, response_json) или (range_id, None) при ошибке/таймауте.
    """
    results = []
    async with httpx.AsyncClient() as client:
        coros = []
        for t in tasks:
            coros.append(
                asyncio.wait_for(
                    fetch(client, t["endpoint"], t["payload"], t.get("title", ""), t.get("headers", "")),
                    timeout=2,
                )
            )
        responses = await asyncio.gather(*coros, return_exceptions=True)
        for t, resp in zip(tasks, responses, strict=False):
            if isinstance(resp, Exception) or resp is None:
                results.append((t["range_id"], None))
                logger.warning(f"Отправлено платежке/провайдеру: {t}\n Ответ: {resp}")
            else:
                results.append((t["range_id"], resp))
                logger.info(f"Получен ответ: {resp}")
    return results


def get_best_requisite(m_contract: MerchantContracts, incoming_amount, ranges, start, og_amount=0, way_in=None) -> Orders:
    fake_order = Orders(
        id=uuid.uuid4(), direction=m_contract.direction, merchant=m_contract.merchant, incoming_amount=incoming_amount, og_amount=og_amount
    )
    tasks = []
    for r in ranges:
        if way_in:
            headers, payload = gen_payload(r.contract.trader, fake_order, way_in)
            tasks.append(
                {
                    "range_id": str(r.id),
                    "endpoint": r.contract.trader.address_received,
                    "payload": payload,
                    "title": r.contract.trader.title,
                    "headers": headers,
                }
            )
        else:
            for way in m_contract.ways.values(
                "code"
            ):  # TODO возможно надо генерить новый ид для каждого метода, Так же возможно нужно как то определять какой метод раньше
                headers, payload = gen_payload(r.contract.trader, fake_order, way.get("code"))
                tasks.append(
                    {
                        "range_id": str(r.id),
                        "endpoint": r.contract.trader.address_received,
                        "payload": payload,
                        "title": r.contract.trader.title,
                        "headers": headers,
                    }
                )
    responses = async_to_sync(query_trader_requisites)(tasks)
    results = []
    for range_id, data in responses:
        if not data:
            continue
        trader_obj = ranges.get(id=range_id).contract.trader
        trader_handler = ORDER_DATA.get(trader_obj.title)
        trader_order_data = trader_handler(data)
        card = trader_order_data.requisite_card()
        phone = trader_order_data.requisite_phone()
        fio = trader_order_data.requisite_fio()
        # account = trader_order_data
        # bank_id_code = trader_order_data
        update_status_url = trader_order_data.status_url()
        method_requisite = trader_order_data.payment_method()
        bank_requisite = trader_order_data.bank()
        if not bank_requisite:
            txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком: ({bank_requisite})", extra={"start_time": start})
            continue
        current_range = next((x for x in ranges if str(x.id) == range_id), None)
        tc = current_range.contract
        if not tc.trader.is_active:
            continue
        currency = Currencies.objects.filter(asset=tc.direction.give_away.asset, bank__code=bank_requisite).first()
        if not currency:
            txn_logger.warning(f"Currencies not found: asset {tc.direction.give_away.asset}, bank {bank_requisite}", extra={"start_time": start})
            continue
        conditions = Q()
        if card:
            conditions |= Q(card_number=card)
        if phone:
            conditions |= Q(phone_number=phone)
        existing = TraderDetails.objects.filter(trader=tc.trader, currency=currency).filter(conditions).first() if conditions else None
        if existing:
            if not existing.is_details_active:
                continue
            td = existing
        else:
            td = TraderDetails.objects.create(
                trader=tc.trader,
                currency=currency,
                card_number=card,
                fio=fio,
                phone_number=phone,
                is_details_active=True,
            )
        results.append((current_range, td, update_status_url, method_requisite))
    if not results:
        if og_amount == 0 and m_contract.amount_up:
            txn_logger.info(
                f"Retry get_best_requisite: initial amount {incoming_amount} failed, retry with {incoming_amount + 1}", extra={"start_time": start}
            )
            return get_best_requisite(m_contract, incoming_amount + 1, ranges, start, og_amount=incoming_amount)
        txn_logger.info(
            f"Create order failed: Не удалось получить реквизиты (og_amount={og_amount}, last_amount={incoming_amount})", extra={"start_time": start}
        )
        raise serializers.ValidationError(f"Не удалось получить реквизиты (og_amount={og_amount}, last_amount={incoming_amount})")

    # Выбор наименьшей комиссии
    best_range, best_td, check_status_url, way = min(results, key=lambda x: x[0].fee)
    calc_data_fee = CalcCourse().get_all_fee(m_contract.direction, incoming_amount, m_contract.stock_market, m_contract.fee, best_range.fee)
    way = Way.objects.get(code=way)
    fake_order.check_status_url = check_status_url
    fake_order.way = way
    fake_order.requisite = best_td
    fake_order.trader = best_td.trader
    fake_order.outgoing_amount = calc_data_fee["outgoing"]
    fake_order.rate = calc_data_fee["sm_course"]
    fake_order.stock_market = m_contract.stock_market
    fake_order.country = m_contract.direction.give_away.bank.country
    fake_order.commission = calc_data_fee["abs_fee"]
    fake_order.commission_trader = calc_data_fee["trader_fee"]
    fake_order.commission_agent = calc_data_fee["agent_fee"]
    fake_order.commission_owner = calc_data_fee["owner_fee"]
    fake_order.merchant_deadline = m_contract.sla
    fake_order.trader_deadline = m_contract.lifetime_order
    return fake_order


def gen_payload(trader: Trader, order: Orders, way):
    """Возвращает (headers, payload)"""
    match trader.title:
        case "XPayments":
            return {}, XPayments().create_order(order)
        case "Cryptopoly":
            return Cryptopoly().create_order(order, trader, way)
        case "PayUp":
            return PayUp().create_order(order, way)
        case "Sweets":
            return Sweets().create_order(order, way)
        case "GoldenPay":
            return GoldenPay().create_order(order, way)
        case _:
            return {}, {"currency": order.direction.give_away.code}


class BasicOrdersSerializer(serializers.Serializer):
    contract = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)

    id = serializers.IntegerField(read_only=True)

    def create(self, validated_data) -> Orders:
        start = timezone.now()
        contract_id = validated_data.get("contract")
        incoming_amount = float(validated_data.get("sum"))
        invid = validated_data.get("invid")

        txn_logger.info(f"Creating order: Создаем заявку {invid}")
        merchant_contracts = MerchantContracts.objects.filter(id=contract_id)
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
        ranges = (
            TraderContractRange.objects.select_related("contract__trader")
            .prefetch_related("contract__ways")
            .filter(
                contract__asset=merchant_contract.asset,
                min_limit__lte=incoming_amount,
                max_limit__gte=incoming_amount,
                contract__trader__is_active=True,
                contract__ways__in=ways_qs,
            )
            .distinct()
            .order_by("fee")
        )
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных платежек по условию контракта", extra={"start_time": start})
            raise serializers.ValidationError("Нет доступных платежек по лимитам")
        requisite, fee, check_status_url, fake_order = get_best_requisite(merchant_contract, incoming_amount, ranges, start)
        agent_commission = 0.0
        calc_data_fee = CalcCourse().get_all_fee(
            merchant_contract.direction, incoming_amount, merchant_contract.stock_market, merchant_contract.fee, fee, agent_commission
        )
        order_data = {
            "id": fake_order.id,
            "direction": merchant_contract.direction,
            "merchant": merchant_contract.merchant,
            "trader": requisite.trader,
            "requisite": requisite,
            "incoming_amount": incoming_amount,
            "outgoing_amount": calc_data_fee["outgoing"],
            "country": merchant_contract.direction.give_away.bank.country,
            "rate": calc_data_fee["sm_course"],
            "stock_market": merchant_contract.stock_market,
            "invid": invid,
            "card": validated_data.get("card", ""),
            "commission": calc_data_fee["abs_fee"],
            "commission_trader": calc_data_fee["trader_fee"],
            "commission_agent": calc_data_fee["agent_fee"],
            "commission_owner": calc_data_fee["owner_fee"],
            "merchant_deadline": merchant_contract.sla,
            "trader_deadline": merchant_contract.lifetime_order,
        }
        if fake_order.og_amount:
            order_data["og_amount"] = fake_order.og_amount
        order = Orders.objects.create(**order_data)

        order.pending()
        order_deadlines(order)
        run_check_status(order)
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
