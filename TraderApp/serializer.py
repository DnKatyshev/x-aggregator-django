import logging

from rest_framework.exceptions import ValidationError
from rest_framework.fields import SerializerMethodField
from rest_framework.serializers import (
    ModelSerializer,
    DecimalField,
    BooleanField,
    DateTimeField,
    UUIDField,
    CharField,
)
from .models import Trader, TraderDetails
from rest_framework import serializers

from MainApp.models import Currencies
from .models import Trader, TraderDetails

logger = logging.getLogger(__name__)


class TraderDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TraderDetails
        # перечисляем поля, которые придут из запроса
        fields = [
            "card_number",
            "fio",
            "phone_number",
            "is_details_active",
            "blocked_at",
        ]
