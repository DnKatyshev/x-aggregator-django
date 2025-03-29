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


class ExchangeRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_id = models.CharField(max_length=255, unique=True, verbose_name='Номер заявки', help_text='Номер заявки отправленный мерчантом')
    # merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name='Мерчант')
    # contractor = models.ForeignKey(Trader, blank=True, null=True, on_delete=models.CASCADE, verbose_name='Обработчик заявки') # Трейдер
    # creds_id = models.ForeignKey('trader.CredsTrader', blank=True, null=True, on_delete=models.CASCADE,
    #                              verbose_name='Креды трейдера')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Резерв')
    amount_by_currency = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Резерв в валюте')
    amount_by_currency_merchant = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Резерв в валюте мерчанта')
    amount_by_currency_trader = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Резерв в валюте трейдера (платформы)')

    # method = models.CharField(max_length=255)

    county = models.CharField(max_length=255, verbose_name='Страна')
    currency = models.CharField(max_length=255, verbose_name='Валюта')

    # Withdraw
    # holder_name_rec = models.CharField(max_length=255)
    # number_rec = models.CharField(max_length=255, blank=True, null=True)
    # bank = models.CharField(max_length=255)

    class Status(models.TextChoices):
        PENDING = 'pending'
        COMPLETED = 'confirmed'
        EXPIRED = 'expired'
        DISPUTE = 'dispute'
        CANCELED = 'canceled'

    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING, verbose_name='Статус заявки')

    class DealType(models.TextChoices):
        DEPOSIT = 'deposit'
        WITHDRAW = 'withdraw'

    type = models.CharField(max_length=50, choices=DealType.choices, verbose_name='Тип заяввки')

    rate = models.FloatField(default=.00, verbose_name='Курс')
    source_rate = models.CharField(max_length=50, verbose_name='Источник курса')

    # # Вывод средств
    # decode_holder_name_client = models.CharField(max_length=255, blank=True, null=True)
    # decode_number_client = models.CharField(max_length=255, blank=True, null=True)
    # decode_bank_client = models.CharField(max_length=255, blank=True, null=True)
    #
    # # ecom
    # decode_expiration_date_card_client = models.DateField(blank=True, null=True)
    # decode_cvv_client = models.CharField(max_length=4, blank=True, null=True)
    #
    # completed_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Запрос на обмен"
        verbose_name_plural = "Запросы на обмен"

    def __str__(self):
        return self.order_id
