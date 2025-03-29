import uuid
import hashlib
from django.db import models
from decimal import Decimal

from config import settings

class Merchant(models.Model):
    id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )  # Идентификатор мерчанта

    user_account = models.ForeignKey(
        "accounts.UserAccounts",
        on_delete=models.CASCADE,
        related_name="merchant",
        verbose_name="Пользователь",  # Пользователь, связанный с мерчантом
        blank=True,
        null=True
    )

    title = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Название"
    )  # Название мерчанта

    balance = models.FloatField(
        default=.00, verbose_name='Баланс'
    )  # Баланс мерчанта

    hash_api_key = models.CharField(
        max_length=255, blank=True, null=True, verbose_name='API ключ'
    )  # API ключ для API мерчанта

    status = models.BooleanField(
        default=False, verbose_name='Активно?'
    )  # Статус активности мерчанта (активен или нет)

    total_settl = models.FloatField(
        default=.0, verbose_name='Сколько было выводов'
    )  # Общее количество выводов средств

    sla_trades = models.IntegerField(
        default=15, verbose_name='SLA сделок'
    )  # SLA (срок выполнения) для сделок

    sla_appeals = models.IntegerField(
        default=30, verbose_name='SLA споров'
    )  # SLA для споров

    max_amount_sla = models.IntegerField(
        default=150, verbose_name='Максимальная сумма SLA'
    )  # Максимальная сумма для SLA

    commission_trader = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0.00'), verbose_name='Комиссия трейдера (%)'
    )  # Комиссия трейдера в процентах

    commission_merchant = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0.00'), verbose_name='Комиссия мерчанта (%)'
    )  # Комиссия мерчанта в процентах

    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата создания"
    )  # Дата и время создания записи

    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="Дата обновления"
    )  # Дата и время последнего обновления записи

    class Meta:
        verbose_name = "Сущность мерчанта"
        verbose_name_plural = "Сущность мерчанта"
    
    def save(self, *args, **kwargs):
        if not self.hash_api_key:
            data = f"{self.id}:{settings.SECRET_KEY}".encode('utf-8')
            self.hash_api_key = hashlib.sha256(data).hexdigest()
        if self.balance is not None:
            self.balance = round(self.balance, 6)
        super().save(*args, **kwargs)
