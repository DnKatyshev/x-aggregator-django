import logging

from rest_framework.exceptions import ValidationError
from rest_framework.fields import SerializerMethodField
from rest_framework.serializers import ModelSerializer, DecimalField, BooleanField, DateTimeField, UUIDField, CharField
from .models import Trader, TraderDetails
from rest_framework import serializers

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

class TraderDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TraderDetails
        # перечисляем поля, которые придут из запроса
        fields = ['card_number', 'fio', 'phone_number', 'is_details_active', 'blocked_at']
