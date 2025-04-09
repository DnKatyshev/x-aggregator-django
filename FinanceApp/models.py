import uuid

from django.db import models

from MainApp.models import Directions, Countries, StockMarkets
from MerchantApp.models import Merchant
from TraderApp.models import Trader


class Orders(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        COMPLETED = 'confirmed'
        EXPIRED = 'expired'
        DISPUTE = 'dispute'
        CANCELED = 'canceled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name='Направление')
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name='Мерчант')
    trader = models.ForeignKey(Trader, blank=True, null=True, on_delete=models.CASCADE, verbose_name='Трейдер')
    incoming_amount = models.FloatField(verbose_name='Резерв входящей валюты')
    outgoing_amount = models.FloatField(verbose_name='Резерв исходящей валюты')
    country = models.ForeignKey(Countries, on_delete=models.CASCADE, blank=True, verbose_name='Страна')
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING, verbose_name='Статус заявки')
    rate = models.FloatField(default=.00, verbose_name='Курс')
    stock_market = models.ForeignKey(StockMarkets, on_delete=models.CASCADE, verbose_name='Биржа')
    invid = models.CharField(max_length=255, verbose_name='ИД ордера мерчанта', blank=True, null=True)
    card = models.CharField(max_length=255, verbose_name='ИД карты', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    commission = models.FloatField(default=.00, verbose_name='Общая комиссия',
                                   help_text='Общая комиссия за заявку в USDT')
    commission_trader = models.FloatField(default=.00, verbose_name='Комиссия трейдера',
                                          help_text='Комиссия за заявку в USDT')
    commission_agent = models.FloatField(default=.00, verbose_name='Комиссия агента', blank=True, null=True,
                                         help_text='Комиссия за заявку в USDT')

    class Meta:
        verbose_name = "Заявка на обмен"
        verbose_name_plural = "Заявки на обмен"

    def __str__(self):
        return f'{self.incoming_amount}{self.direction.give_away.name} -> {self.outgoing_amount}{self.direction.receive.name}'


# @receiver(post_save, sender=Deposit)
# def start_check_deposit_task(sender, instance, created, **kwargs):
#     if created and instance.status == 'not_paid':
#         # Запускаем задачу проверки сразу после создания депозита.
#         check_deposit_payment_for_deposit.apply_async(args=[instance.id], countdown=10)

class Deposit(models.Model):
    dep_choices = [("insurance", "Страховой"), ("working", "Рабочий")]
    STATUS_CHOICES = [
        ('not_paid', 'Не оплачен'),
        ('paid', 'Оплачен'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, related_name="deposits", verbose_name="Трейдер")
    amount = models.FloatField(default=.00, verbose_name="Сумма пополнения USDT")
    wallet_address = models.CharField(max_length=255, verbose_name="Адрес кошелька")
    deposit_type = models.CharField(max_length=50, choices=dep_choices, verbose_name="Тип депозита")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='not_paid', verbose_name="Статус")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата пополнения")

    class Meta:
        verbose_name = "Пополнение трейдера"
        verbose_name_plural = "Пополнения трейдеров"

    def __str__(self):
        return f"{self.id} - {self.status} - {self.trader}"
    

class Withdraw(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name='Мерчант')
    amount = models.FloatField(verbose_name='Сумма')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обобновления")

    class Meta:
        verbose_name = "Вывод средств мерчанта"
        verbose_name_plural = "Выводы средств мерчантов"

    def __str__(self):
        return f"{self.id} - {self.status}"
