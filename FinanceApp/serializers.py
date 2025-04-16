import asyncio
import logging

import httpx
from asgiref.sync import sync_to_async, async_to_sync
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
    operation = serializers.CharField(required=False, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)


    def create(self, validated_data):
        currency = validated_data.get('currency', 'RUB')
        bank = validated_data.get('bank')
        operation = validated_data.get('operation', 'Пополнение')
        sum_value = validated_data.get('sum')
        merchant = validated_data.get('merchant')

        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant)
        contracts_count = merchant_contracts.count()
        if contracts_count == 0:
            raise serializers.ValidationError('Контракт мерчанта не найден')
        elif contracts_count == 1:
            merchant_contract = merchant_contracts.first()
            if not self._is_valid_contract(merchant_contract, currency, bank, operation):
                raise serializers.ValidationError('Валюта или банк не соответствует контракту')
        else:
            merchant_contract = None
            for con in merchant_contracts:
                if self._is_valid_contract(con, currency, bank, operation):
                    merchant_contract = con
                    break
            if not merchant_contract:
                raise serializers.ValidationError('Контракт мерчанта не найден')
        incoming_amount = float(sum_value)
        calc_data = CalcCourse().get(merchant_contract, incoming_amount)
        outgoing_amount = calc_data['outgoing']
        requisites = async_to_sync(async_fetch_and_create_trader_details)(
            incoming_amount, merchant_contract, calc_data['abs_fee']
        )
        if not requisites:
            raise serializers.ValidationError('Реквизиты трейдеров не получены')
        range_obj, requisite, commission_trader = min(requisites, key=lambda x: x[2])
        order_data = {
            'direction': merchant_contract.direction,
            'merchant': merchant_contract.merchant,
            'trader': range_obj.contract.trader,
            'requisite': requisite,
            'incoming_amount': incoming_amount,
            'outgoing_amount': outgoing_amount,
            'country': Countries.objects.get(code='RUS'),  # TODO: определить страну по контракту или активу
            'rate': calc_data['sm_course'],
            'stock_market': merchant_contract.stock_market,
            'invid': validated_data.get('invid'),
            'card': validated_data.get('card', ''),
            'commission': calc_data['abs_fee'],
            'commission_trader': commission_trader,
            'commission_agent': 0,  # TODO: добавить расчет комиссии агента
            'merchant_deadline': merchant_contract.sla,
            'trader_deadline': merchant_contract.lifetime_order,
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
        if operation == 'Пополнение':
            valid_currency = (
                    contract.direction.give_away.asset.code == currency or
                    contract.direction.receive.asset.code == 'USDT'
            )
            valid_bank = contract.direction.give_away.bank.code == bank
        elif operation == 'Вывод':
            valid_currency = (
                    contract.direction.receive.asset.code == currency or
                    contract.direction.give_away.asset.code == 'USDT'
            )
            valid_bank = contract.direction.receive.bank.code == bank
        else:
            raise serializers.ValidationError('Неподдерживаемая операция')
        return valid_currency and valid_bank


async def fetch(client: httpx.AsyncClient, endpoint: str, payload: dict, trader_title: str) -> dict:
    """
    Асинхронно отправляет HTTP POST запрос к трейдеру.
    При успешном ответе возвращает данные в формате JSON,
    при ошибке или таймауте — None.
    """
    try:
        response = await client.post(endpoint, json=payload, timeout=10)
        response.raise_for_status()
    except httpx.RequestError as e:
        logger.warning(f"Ошибка при отправке запроса трейдеру {trader_title} по адресу {endpoint}: {e}")
        return None
    else:
        logger.info(f"Запрос трейдеру {trader_title} отправлен успешно, статус: {response.status_code}")
        return response.json()


async def async_fetch_and_create_trader_details(incoming_amount, merchant_contract, abs_fee):
    """
    Асинхронно перебирает объекты TraderContractRange, удовлетворяющие условиям по направлению и лимитам,
    отправляет запросы для получения деталей трейдера и создает объекты TraderDetails.
    Возвращает список кортежей:
        (trader_contract_range, trader_details, commission_trader)
    """
    results = []
    async with httpx.AsyncClient() as client:
        qs = TraderContractRange.objects.filter(
            contract__direction__give_away=merchant_contract.direction.give_away,
            min_limit__lte=incoming_amount,
            max_limit__gte=incoming_amount
        ).order_by('fee')
        tasks = []
        mapping = []
        async for range_obj in qs:
            trader_contract = range_obj.contract
            payload = {"currency": trader_contract.direction.give_away.code}
            task = asyncio.wait_for(
                fetch(client, trader_contract.trader.address_received, payload, trader_contract.trader.title),
                timeout=0.5
            )
            tasks.append(task)
            mapping.append(range_obj)
        responses = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []
    for range_obj, resp in zip(mapping, responses):
        if isinstance(resp, Exception) or resp is None:
            continue
        data = resp
        trader_contract = range_obj.contract
        trader_details = await sync_to_async(TraderDetails.objects.create)(
            trader=trader_contract.trader,
            currency=trader_contract.direction.give_away,
            card_number=data.get("card_number"),
            fio=data.get("fio"),
            phone_number=data.get("phone_number"),
            is_details_active=True
        )
        commission_trader = abs_fee * (range_obj.fee * 0.1)
        results.append((range_obj, trader_details, commission_trader))
    return results

class BasicOrdersSerializer(serializers.Serializer):
    contract = serializers.CharField(required=True, write_only=True, allow_blank=False)
    sum = serializers.CharField(required=True, write_only=True, allow_blank=False)
    signature = serializers.CharField(required=True, write_only=True, allow_blank=False)
    invid = serializers.CharField(required=True, write_only=True, allow_blank=False)
    card = serializers.CharField(required=False, write_only=True, default="", allow_blank=True)

    def create(self, validated_data) -> Orders:
        contract_id = validated_data.get('contract')
        incoming_amount = validated_data.get('sum')
        merchant_contracts = MerchantContracts.objects.filter(id=contract_id)
        match merchant_contracts.count():
            case 0:
                raise serializers.ValidationError('Контракт мерчанта не найден')
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                raise serializers.ValidationError('Контракт мерчанта не найден')
        calc_data = CalcCourse().get(merchant_contract, incoming_amount)
        outgoing_amount = calc_data['outgoing']
        requisites = async_to_sync(async_fetch_and_create_trader_details)(
            incoming_amount, merchant_contract, calc_data['abs_fee']
        )
        if not requisites:
            raise serializers.ValidationError('Реквизиты трейдеров не получены')

        # Выбираем вариант с минимальной комиссией для трейдера
        range_obj, requisite, commission_trader = min(requisites, key=lambda x: x[2])
        order_data = {
            'direction': merchant_contract.direction,
            'merchant': merchant_contract.merchant,
            'trader': range_obj.contract.trader,
            'requisite': requisite,
            'incoming_amount': incoming_amount,
            'outgoing_amount': outgoing_amount,
            'country': Countries.objects.get(code='RUS'),  # TODO: определить страну по контракту или активу
            'rate': calc_data['sm_course'],
            'stock_market': merchant_contract.stock_market,
            'invid': validated_data.get('invid'),
            'card': validated_data.get('card', ''),
            'commission': calc_data['abs_fee'],
            'commission_trader': commission_trader,
            'commission_agent': 0,  # TODO: добавить расчет комиссии агента
            'merchant_deadline': merchant_contract.sla,
            'trader_deadline': merchant_contract.lifetime_order,
        }
        order = Orders.objects.create(**order_data)
        order.pending()
        order_deadlines(order)
        return order
