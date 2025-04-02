import uuid
from django.db import models

from MainApp.models import Directions, StockMarkets
from UsersApp.models import UserAccounts


class Merchant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)  # Идентификатор мерчанта
    user_account = models.ForeignKey(UserAccounts, on_delete=models.CASCADE, related_name="merchant",
                                     verbose_name="Пользователь")
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")  # Название мерчанта
    balance = models.FloatField(default=.00, verbose_name='Баланс мерчанта в USDT')  # Баланс мерчанта
    is_active = models.BooleanField(default=False, verbose_name='Активен?')  # Статус активности мерчанта (активен или нет)
    callback = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback")  # Callback для обработанных заявок
    callback_order = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback заявки")  # Callback для заявок
    callback_appeal = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback спора")  # Callback для споров
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")  # Дата и время создания записи
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")  # Дата и время последнего обновления записи

    def __str__(self):
        return f'{self.title}'

    class Meta:
        verbose_name = "Мерчант"
        verbose_name_plural = "Мерчанты"

    def save(self, *args, **kwargs):
        if self.balance is not None:
            self.balance = round(self.balance, 6)
        super().save(*args, **kwargs)


class MerchantContracts(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name='Мерчант')
    stock_market = models.ForeignKey(StockMarkets, on_delete=models.CASCADE, verbose_name='Биржа')
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name='Направление')
    fee = models.FloatField(default=.00, verbose_name='Комиссия')
    min_amount = models.FloatField(default=.00, verbose_name='Минимальная сумма')
    max_amount = models.FloatField(default=.00, verbose_name='Максимальная сумма')
    sla = models.IntegerField(default=15, verbose_name='Время на пополнение',
                              help_text='Время за которое клиент должен пополнить')
    lifetime_order = models.IntegerField(default=30, verbose_name='Время жизни заявки')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Контракт мерчанта"
        verbose_name_plural = "Контракты мерчантов"

    def __str__(self):
        return f'{self.merchant}{self.direction}'
