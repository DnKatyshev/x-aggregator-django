from rest_framework import serializers

from MainApp.models import Directions, Currencies, Banks, Countries, StockMarkets
from MerchantApp.models import MerchantContracts, Merchant
from TraderApp.models import TraderContract, Trader, TraderDetails
from utils.calculate import calc_course_for_order
from .models import Orders
from .utils import order_deadlines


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

        # Определяем контракт мерчанта
        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant)
        contracts_count = merchant_contracts.count()
        if contracts_count == 0:
            raise serializers.ValidationError('Контракт мерчанта не найден')
        elif contracts_count == 1:
            contract = merchant_contracts.first()
            if not self._is_valid_contract(contract, currency, bank, operation):
                raise serializers.ValidationError('Валюта или банк не соответствует контракту')
        else:
            contract = None
            for con in merchant_contracts:
                if self._is_valid_contract(con, currency, bank, operation):
                    contract = con
                    break
            if not contract:
                raise serializers.ValidationError('Контракт мерчанта не найден')

        # Вычисляем исходящую сумму
        incoming_amount = float(sum_value)
        calc_data = calc_course_for_order(incoming_amount, contract)
        outgoing_amount = calc_data['outgoing']

        # Получаем данные для ордера
        requisites = []
        for trader_contract in TraderContract.objects.filter(direction=contract.direction):
            if trader_contract.min_limit <= float(incoming_amount) <= trader_contract.max_limit:
                for requisite in trader_contract.requisites.all():
                    if requisite.is_details_active:
                        requisites.append((trader_contract, requisite))
        trader_contract, requisite = requisites[0]  # TODO Нужно реализовать выборку среди реквезитов
        if not requisite:
            raise serializers.ValidationError('Реквизиты не найдены')
        order_data = {
            'direction': contract.direction,
            'merchant': contract.merchant,
            'trader': trader_contract.trader,
            'requisite': requisite,
            'incoming_amount': incoming_amount,
            'outgoing_amount': outgoing_amount,
            'country': Countries.objects.get(code='RUS'),  # TODO: определить страну по контракту или активу
            'rate': calc_data['sm_course'],
            'stock_market': contract.stock_market,
            'invid': validated_data.get('invid'),
            'card': validated_data.get('card', ''),
            'commission': calc_data['abs_fee'],
            'commission_trader': calc_data['abs_fee'] * (trader_contract.fee * 0.1),
            'commission_agent': 0,  # TODO: добавить расчет комиссии агента
            'merchant_deadline': contract.sla,
            'trader_deadline': contract.lifetime_order,
        }

        # Создаем и возвращаем новый ордер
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
                contract = merchant_contracts.first()

        calc_data = calc_course_for_order(float(incoming_amount), contract)
        outgoing_amount = calc_data['outgoing']

        requisites = []
        for trader_contract in TraderContract.objects.filter(direction=contract.direction):
            if trader_contract.min_limit <= float(incoming_amount) <= trader_contract.max_limit:
                for requisite in trader_contract.requisites.all():
                    if requisite.is_details_active:
                        requisites.append((trader_contract, requisite))
        trader_contract, requisite = requisites[0]  # TODO Нужно реализовать выборку среди реквезитов
        if not requisite:
            raise serializers.ValidationError('Реквизиты не найдены')
        order_data = {
            'direction': contract.direction,
            'merchant': contract.merchant,
            'trader': trader_contract.trader,
            'requisite': requisite,
            'incoming_amount': incoming_amount,
            'outgoing_amount': outgoing_amount,
            'country': Countries.objects.get(code='RUS'),  # TODO: определить страну по контракту или активу
            'rate': calc_data['sm_course'],
            'stock_market': contract.stock_market,
            'invid': validated_data.get('invid'),
            'card': validated_data.get('card', ''),
            'commission': calc_data['abs_fee'],
            'commission_trader': calc_data['abs_fee'] * (trader_contract.fee * 0.1),
            'commission_agent': 0,  # TODO: добавить расчет комиссии агента
            'merchant_deadline': contract.sla,
            'trader_deadline': contract.lifetime_order,
        }
        order = Orders.objects.create(**order_data)
        order.pending()
        order_deadlines(order)
        return order
