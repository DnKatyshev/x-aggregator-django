import asyncio
import logging

import httpx
from asgiref.sync import sync_to_async, async_to_sync
from django.db.models import Q
from rest_framework import serializers

from MainApp.models import Countries
from MerchantApp.models import MerchantContracts
from TraderApp.models import TraderDetails, TraderContractRange
from utils.calculate import CalcCourse
from .models import Orders
from .utils import order_deadlines

logger = logging.getLogger(__name__)


class OrdersSerializer(serializers.Serializer):
    currency = serializers.CharField(required=False, write_only=True, allow_blank=False)
    merchant = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    bank = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    operation = serializers.CharField(
        required=False, write_only=True, allow_blank=False
    )
    card = serializers.CharField(
        required=False, write_only=True, default="", allow_blank=True
    )

    def create(self, validated_data):
        currency = validated_data.get("currency", "RUB")
        bank = validated_data.get("bank")
        operation = validated_data.get("operation", "Пополнение")
        sum_value = validated_data.get("sum")
        merchant = validated_data.get("merchant")

        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant)
        contracts_count = merchant_contracts.count()
        if contracts_count == 0:
            raise serializers.ValidationError("Контракт мерчанта не найден")
        elif contracts_count == 1:
            merchant_contract = merchant_contracts.first()
            if not self._is_valid_contract(
                merchant_contract, currency, bank, operation
            ):
                raise serializers.ValidationError(
                    "Валюта или банк не соответствует контракту"
                )
        else:
            merchant_contract = None
            for con in merchant_contracts:
                if self._is_valid_contract(con, currency, bank, operation):
                    merchant_contract = con
                    break
            if not merchant_contract:
                raise serializers.ValidationError("Контракт мерчанта не найден")
        incoming_amount = float(sum_value)
        if (merchant_contract.min_amount > incoming_amount) and (
            incoming_amount > merchant_contract.max_amount
        ):
            raise serializers.ValidationError(
                "Заявка не подзодит под условия контракта"
            )
        calc_data = CalcCourse().get(merchant_contract, incoming_amount)
        outgoing_amount = calc_data["outgoing"]
        ranges = TraderContractRange.objects.filter(
            contract__direction=merchant_contract.direction,
            min_limit__lte=incoming_amount,
            max_limit__gte=incoming_amount,
        ).order_by("fee")
        if not ranges:
            raise serializers.ValidationError("Нет доступных трейдеров по лимитам")
        tasks = [
            {
                "range_id": str(r.id),
                "endpoint": r.contract.trader.address_received,
                "payload": {"currency": r.contract.direction.give_away.code},
                "title": r.contract.trader.title,
            }
            for r in ranges
        ]
        responses = async_to_sync(query_trader_requisites)(tasks)
        requisite, fee = get_best_requisite(responses, ranges)
        order_data = {
            "direction": merchant_contract.direction,
            "merchant": merchant_contract.merchant,
            "trader": requisite.trader,
            "requisite": requisite,
            "incoming_amount": incoming_amount,
            "outgoing_amount": outgoing_amount,
            "country": Countries.objects.get(
                code="RUS"
            ),  # TODO: определить страну по контракту или активу
            "rate": calc_data["sm_course"],
            "stock_market": merchant_contract.stock_market,
            "invid": validated_data.get("invid"),
            "card": validated_data.get("card", ""),
            "commission": calc_data["abs_fee"],
            "commission_trader": calc_data["abs_fee"] * (fee * 0.1),
            "commission_agent": 0,  # TODO: добавить расчет комиссии агента
            "merchant_deadline": merchant_contract.sla,
            "trader_deadline": merchant_contract.lifetime_order,
        }
        order = Orders.objects.create(**order_data)
        order.pending()
        order_deadlines(order)
        return order

    @staticmethod
    def _is_valid_contract(contract, currency, bank, operation):
        """
        Проверяет, соответствует ли контракт заданной валюте и банку в зависимости от операции.
        """
        if operation == "Пополнение":
            valid_currency = (
                contract.direction.give_away.asset.code == currency
                or contract.direction.receive.asset.code == "USDT"
            )
            valid_bank = contract.direction.give_away.bank.code == bank
        elif operation == "Вывод":
            valid_currency = (
                contract.direction.receive.asset.code == currency
                or contract.direction.give_away.asset.code == "USDT"
            )
            valid_bank = contract.direction.receive.bank.code == bank
        else:
            raise serializers.ValidationError("Неподдерживаемая операция")
        return valid_currency and valid_bank


async def fetch(
    client: httpx.AsyncClient, endpoint: str, payload: dict, trader_title: str
) -> dict or None:
    """
    Асинхронно отправляет HTTP POST запрос к трейдеру.
    При успешном ответе возвращает данные в формате JSON,
    при ошибке или таймауте — None.
    """
    try:
        response = await client.post(endpoint, json=payload, timeout=10)
        response.raise_for_status()
    except httpx.RequestError as e:
        logger.warning(
            f"Ошибка при отправке запроса трейдеру {trader_title} по адресу {endpoint}: {e}"
        )
        return None
    else:
        logger.info(
            f"Запрос трейдеру {trader_title} отправлен успешно, статус: {response.status_code}"
        )
        return response.json()


async def query_trader_requisites(tasks):
    """
    Асинхронно шлёт HTTP-запросы к трейдерам.
    Возвращает список кортежей (range_id, response_json) или (range_id, None) при ошибке/таймауте.
    """
    results = []
    async with httpx.AsyncClient() as client:
        coros = []
        for t in tasks:
            coros.append(
                asyncio.wait_for(
                    fetch(client, t["endpoint"], t["payload"], t.get("title", "")),
                    timeout=0.5,
                )
            )
        responses = await asyncio.gather(*coros, return_exceptions=True)
        for t, resp in zip(tasks, responses):
            if isinstance(resp, Exception) or resp is None:
                results.append((t["range_id"], None))
            else:
                results.append((t["range_id"], resp))
    return results


def get_best_requisite(responses, ranges):
    results = []
    for range_id, data in responses:
        if not data:
            continue
        range = next((x for x in ranges if str(x.id) == range_id), None)
        tc = range.contract
        card = data.get("card_number") or None
        phone = data.get("phone_number") or None
        existing = (
            TraderDetails.objects.filter(
                trader=tc.trader, currency=tc.direction.give_away
            )
            .filter(Q(card_number=card) | Q(phone_number=phone))
            .first()
        )
        if existing:
            if not existing.is_details_active:
                continue
            td = existing
        else:
            td = TraderDetails.objects.create(
                trader=tc.trader,
                currency=tc.direction.give_away,
                card_number=card,
                fio=data.get("fio"),
                phone_number=phone,
                is_details_active=True,
            )
        results.append((range, td))
    if not results:
        raise serializers.ValidationError("Не удалось получить реквизиты от трейдеров")

    # Выбор наименьшей комиссии
    best_range, best_td = min(results, key=lambda x: x[0].fee)
    return best_td, best_range.fee


class BasicOrdersSerializer(serializers.Serializer):
    contract = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    card = serializers.CharField(
        required=False, write_only=True, default="", allow_blank=True
    )

    def create(self, validated_data) -> Orders:
        contract_id = validated_data.get("contract")
        incoming_amount = float(validated_data.get("sum"))
        merchant_contracts = MerchantContracts.objects.filter(id=contract_id)
        match merchant_contracts.count():
            case 0:
                raise serializers.ValidationError("Контракт мерчанта не найден")
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                raise serializers.ValidationError("Контракт мерчанта не найден")
        if (merchant_contract.min_amount > incoming_amount) and (
            incoming_amount > merchant_contract.max_amount
        ):
            raise serializers.ValidationError(
                "Заявка не подходит под условия контракта"
            )
        calc_data = CalcCourse().get(merchant_contract, incoming_amount)
        outgoing_amount = calc_data["outgoing"]
        ranges = TraderContractRange.objects.filter(
            contract__direction=merchant_contract.direction,
            min_limit__lte=incoming_amount,
            max_limit__gte=incoming_amount,
        ).order_by("fee")
        if not ranges:
            raise serializers.ValidationError("Нет доступных трейдеров по лимитам")
        tasks = [
            {
                "range_id": str(r.id),
                "endpoint": r.contract.trader.address_received,
                "payload": {"currency": r.contract.direction.give_away.code},
                "title": r.contract.trader.title,
            }
            for r in ranges
        ]
        responses = async_to_sync(query_trader_requisites)(tasks)
        requisite, fee = get_best_requisite(responses, ranges)
        order_data = {
            "direction": merchant_contract.direction,
            "merchant": merchant_contract.merchant,
            "trader": requisite.trader,
            "requisite": requisite,
            "incoming_amount": incoming_amount,
            "outgoing_amount": outgoing_amount,
            "country": Countries.objects.get(
                code="RUS"
            ),  # TODO: определить страну по контракту или активу
            "rate": calc_data["sm_course"],
            "stock_market": merchant_contract.stock_market,
            "invid": validated_data.get("invid"),
            "card": validated_data.get("card", ""),
            "commission": calc_data["abs_fee"],
            "commission_trader": calc_data["abs_fee"] * (fee * 0.1),
            "commission_agent": 0,  # TODO: добавить расчет комиссии агента
            "merchant_deadline": merchant_contract.sla,
            "trader_deadline": merchant_contract.lifetime_order,
        }
        order = Orders.objects.create(**order_data)
        order.pending()
        order_deadlines(order)
        return order
