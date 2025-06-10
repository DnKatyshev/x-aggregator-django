import asyncio
import json
import logging
import uuid

import httpx
from asgiref.sync import async_to_sync
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from django.forms.models import model_to_dict

from MainApp.models import Currencies
from MerchantApp.models import MerchantContracts
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.payup import PayUp
from TraderApp.integrations.sweets import Sweets
from TraderApp.integrations.xpayments import XPayments
from TraderApp.models import Trader, TraderContractRange, TraderDetails, TraderBanks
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
    bank = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    operation = serializers.CharField(required=False, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)

    def create(self, validated_data):
        start = timezone.now()
        currency = validated_data.get("currency", "RUB")
        bank = validated_data.get("bank")
        operation = validated_data.get("operation", "Пополнение")
        sum_value = validated_data.get("sum")
        merchant = validated_data.get("merchant")
        invid = validated_data.get("invid")

        txn_logger.info(f"Creating order: Создаем заявку {invid}")
        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant)
        contracts_count = merchant_contracts.count()
        if contracts_count == 0:
            txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Контракт мерчанта не найден")
        elif contracts_count == 1:
            merchant_contract = merchant_contracts.first()
            if not self._is_valid_contract(merchant_contract, currency, bank, operation, start):
                txn_logger.info("Create order failed: Валюта или банк не соответствует контракту", extra={"start_time": start, "merchant": merchant})
                raise serializers.ValidationError("Валюта или банк не соответствует контракту")
        else:
            merchant_contract = None
            for con in merchant_contracts:
                if self._is_valid_contract(con, currency, bank, operation, start):
                    merchant_contract = con
                    break
            if not merchant_contract:
                txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                raise serializers.ValidationError("Контракт мерчанта не найден")
        incoming_amount = float(sum_value)
        if merchant_contract.min_amount > incoming_amount > merchant_contract.max_amount:
            txn_logger.info("Create order failed: Заявка не подзодит под условия контракта", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Заявка не подзодит под условия контракта")
        ranges = TraderContractRange.objects.filter(
            contract__direction=merchant_contract.direction,
            min_limit__lte=incoming_amount,
            max_limit__gte=incoming_amount,
        ).order_by("fee")
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных трейдеров по лимитам", extra={"start_time": start, "merchant": merchant})
            raise serializers.ValidationError("Нет доступных трейдеров по лимитам")
        requisite, fee, check_status_url, fake_order = get_best_requisite(merchant_contract, incoming_amount, ranges, start)
        agent_commission = 0.0
        calc_data_fee = CalcCourse().get_all_fee(
            merchant_contract.direction, incoming_amount, merchant_contract.stock_market, merchant_contract.fee, fee, agent_commission
        )
        order_data = {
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
        if fake_order:
            order_data["id"] = fake_order.id
        order = Orders.objects.create(**order_data)
        order.pending()
        order_deadlines(order)
        run_check_status(order, check_status_url)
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


def get_best_requisite(m_contract: MerchantContracts, incoming_amount, ranges, start, og_amount=0):
    fake_order = Orders(
        id=uuid.uuid4(), direction=m_contract.direction, merchant=m_contract.merchant, incoming_amount=incoming_amount, og_amount=og_amount
    )
    tasks = []
    for r in ranges:
        headers, payload = gen_payload(r.contract.trader, fake_order)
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
        if card_data := data.get("card"):  # TODO временное решение только по X-payments
            card = card_data.get("number") or None
            phone = card_data.get("telefon") or None
            account = card_data.get("account_number") or None
            bank_id_code = card_data.get("bank_id_code") or None
            fio = card_data.get("fio") or None
            update_status_url = data.get("update_status_url") or None
            tb = TraderBanks.objects.filter(trader__title="XPayments", code=data.get("bank")).first()
            if not tb:
                txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                continue
            else:
                if not tb.goatx_bank:
                    txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                    continue
            bank_requisite = tb.goatx_bank.code
        elif deals_data := data.get("deals"):  # TODO временное решение только по Cryptopoly
            if not deals_data:
                txn_logger.warning(f"Requisite not found", extra={"start_time": start})
                continue
            deals_data = deals_data[0]
            card = deals_data.get("requisites").get("requisites") if "TO_CARD" == deals_data.get("paymentOption") else None
            phone = deals_data.get("requisites").get("requisites") if "SBP" == deals_data.get("paymentOption") else None
            account = deals_data.get("account_number", None) or None
            bank_id_code = deals_data.get("bank_id_code", None) or None
            fio = deals_data.get("requisites").get("holder") or None
            option_requisite = deals_data.get("paymentOption", None)
            update_status_url = data.get("update_status_url") or None
            tb = TraderBanks.objects.filter(trader__title="Cryptopoly", code=deals_data.get("paymentMethod")).first()
            if not tb:
                txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                continue
            else:
                if not tb.goatx_bank:
                    txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                    continue
            bank_requisite = tb.goatx_bank.code
        elif order_data := data.get("order"):  # TODO временное решение только по PayUp
            requisite_data = order_data.get("requisite")
            card = requisite_data.get("value") or None if "CARD" == requisite_data.get("payment_method") else None
            phone = requisite_data.get("value") or None if "MTP" == requisite_data.get("payment_method") else None
            account = requisite_data.get("account_number") or None
            bank_id_code = requisite_data.get("bank_id_code") or None
            fio = requisite_data.get("holder") or None
            option_requisite = requisite_data.get("payment_method")
            update_status_url = data.get("update_status_url") or None
            tb = TraderBanks.objects.filter(trader__title="PayUp", code=requisite_data.get("bank").get("name")).first()
            if not tb:
                txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                continue
            else:
                if not tb.goatx_bank:
                    txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                    continue
            bank_requisite = tb.goatx_bank.code
        elif data.get("platform_id"):  # TODO временное решение только по Sweets
            card = data.get("bank_details") or None if "c2c" == data.get("type_pay") else None
            phone = data.get("bank_details") or None if "sbp" == data.get("type_pay") else None
            account = data.get("account_number") or None
            bank_id_code = data.get("bank_id_code") or None
            fio = data.get("full_name") or None
            option_requisite = data.get("type_pay") or None
            update_status_url = data.get("result_url") or None
            tb = TraderBanks.objects.filter(trader__title="Sweets", code=data.get("bank")).first()
            if not tb:
                txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                continue
            else:
                if not tb.goatx_bank:
                    txn_logger.warning(f"Create order failed: Реквквезиты получены с неизвестым банком", extra={"start_time": start})
                    continue
            bank_requisite = tb.goatx_bank.code
        else:
            card = data.get("card_number") or None
            phone = data.get("phone_number") or None
            account = data.get("account") or None
            bank_id_code = data.get("bank_id_code") or None
            fio = data.get("fio") or None
            bank_requisite = data.get("bank") or None
            option_requisite = data.get("metod") or None
            update_status_url = data.get("update_status_url") or None
        current_range = next((x for x in ranges if str(x.id) == range_id), None)
        tc = current_range.contract
        if not tc.trader.is_active:
            continue
        try:
            currency = Currencies.objects.get(asset=tc.direction.give_away.asset, bank__code=bank_requisite)
        except Exception as e:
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
        results.append((current_range, td, update_status_url))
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
    best_range, best_td, check_status_url = min(results, key=lambda x: x[0].fee)
    return best_td, best_range.fee, check_status_url, fake_order


def gen_payload(trader: Trader, order: Orders):
    match trader.title:
        case "XPayments":
            return {}, XPayments().create_order(order)
        case "Cryptopoly":
            return Cryptopoly().create_order(order, trader)
        case "PayUp":
            return PayUp().create_order(order)
        case "Sweets":
            return Sweets().create_order(order)
        case _:
            return {}, {"currency": order.direction.give_away.code}


class BasicOrdersSerializer(serializers.Serializer):
    contract = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)
    screenshot = serializers.ImageField(required=False, write_only=True)

    id = serializers.IntegerField(read_only=True)

    def create(self, validated_data) -> Orders:
        start = timezone.now()
        contract_id = validated_data.get("contract")
        incoming_amount = float(validated_data.get("sum"))
        invid = validated_data.get("invid")

        screenshot_file = validated_data.pop("screenshot", None)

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
        ranges = (
            TraderContractRange.objects.select_related("contract__trader")
            .filter(
                contract__direction=merchant_contract.direction,
                min_limit__lte=incoming_amount,
                max_limit__gte=incoming_amount,
                contract__trader__is_active=True,
            )
            .order_by("fee")
        )
        if not ranges:
            txn_logger.info("Create order failed: Нет доступных платежек по лимитам, попробуйте с другой суммой", extra={"start_time": start})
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

        if screenshot_file:
            order.screenshot = screenshot_file
            order.save(update_fields=["screenshot"])

        order.pending()
        order_deadlines(order)
        run_check_status(order, check_status_url)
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
