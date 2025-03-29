import uuid

from django.db import models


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

