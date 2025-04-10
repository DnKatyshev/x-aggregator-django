import logging

from rest_framework.exceptions import ValidationError
from rest_framework.fields import SerializerMethodField
from rest_framework.serializers import ModelSerializer, DecimalField, BooleanField, DateTimeField, UUIDField, CharField

from MainApp.models import Currencies
from .models import Trader, TraderDetails

logger = logging.getLogger(__name__)

class TraderSerializer(ModelSerializer):
    id = UUIDField(read_only=True)
    current_balance = DecimalField(max_digits=20, decimal_places=6)
    frozen_balance = DecimalField(max_digits=20, decimal_places=6)
    reward = DecimalField(max_digits=10, decimal_places=2, required=False)
    is_active = BooleanField()
    created_at = DateTimeField(read_only=True)
    updated_at = DateTimeField(read_only=True)

    class Meta:
        model = Trader
        fields = [
            'id',
            'user_account',
            'is_active',
            'current_balance',
            'frozen_balance',
            'reward',
            'created_at',
            'updated_at'
        ]

class TraderDetailsSerializer(ModelSerializer):
    # Идентификатор можно передавать для обновления, при создании он не обязателен.
    currency = CharField(write_only=True)
    currency_display = SerializerMethodField(read_only=True)
    extra_field = CharField(write_only=True, required=False)

    class Meta:
        model = TraderDetails
        fields = ('currency', 'card_number', 'fio', 'phone_number', 'extra_field', 'currency_display')


    def get_currency_display(self, obj):
        return obj.currency.code if obj.currency else None

    def to_internal_value(self, data):
        allowed_keys = {'currency', 'card_number', 'fio', 'phone_number', 'extra_field'}
        received_keys = set(data.keys())
        extra = received_keys - allowed_keys
        if extra:
            logger.info(f"Получены лишние поля, которые игнорируем: {list(extra)}")
        filtered_data = {k: v for k, v in data.items() if k in allowed_keys}
        return super().to_internal_value(filtered_data)

    def validate(self, attrs):
        if not (attrs.get('card_number') or attrs.get('phone_number') or attrs.get('extra_field')):
            raise ValidationError("Необходимо предоставить хотя бы одно поле: card_number, phone_number или extra_field.")
        return attrs

    def create(self, validated_data):
        extra_field = validated_data.pop('extra_field', None)
        if extra_field:
            logger.info(f"extra_field получен, но не сохранён: {extra_field}")
        currency_code = validated_data.pop('currency')
        try:
            currency_instance = Currencies.objects.get(code=currency_code)
        except Currencies.DoesNotExist:
            raise ValidationError({"currency": f"Валюта с кодом '{currency_code}' не найдена."})
        trader = self.context.get('trader')
        return TraderDetails.objects.create(currency=currency_instance, trader=trader, **validated_data)

    def update(self, instance, validated_data):
        if 'currency' in validated_data:
            currency_code = validated_data.pop('currency')
            try:
                currency_instance = Currencies.objects.get(code=currency_code)
                instance.currency = currency_instance
            except Currencies.DoesNotExist:
                raise ValidationError({"currency": f"Валюта с кодом '{currency_code}' не найдена."})
        return super().update(instance, validated_data)
