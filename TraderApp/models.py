import uuid
<<<<<<< HEAD
from django.db import models
from MainApp.models import Directions
from UsersApp.models import UserAccounts


class Trader(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_account = models.ForeignKey(UserAccounts, on_delete=models.CASCADE, related_name="trader",
                                     verbose_name="Пользователь")
    is_active = models.BooleanField(default=True, verbose_name='Активен?')
    # #Можно спросить у Даррела насчёт этого current_balance, frozen_balance, reward
    balance = models.FloatField(default=.00, verbose_name='Актуальный баланс трейдера')
    frozen_balance = models.FloatField(default=.00, verbose_name='Замороженный баланс трейдера')
    # #Можно спросить у Даррела насчёт этого. Зачем сохранять награду в базе данных?
    reward = models.FloatField(default=0.00, verbose_name='Вознаграждение трейдера')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    # Метод сохранения с округлением значений баланса и вознаграждения
    def save(self, *args, **kwargs):
        if self.balance is not None:
            self.balance = round(self.balance, 6)  # Округление баланса до 6 знаков после запятой
        if self.frozen_balance is not None:
            self.frozen_balance = round(self.frozen_balance, 6)  # Округление замороженного баланса
        if self.reward is not None:
            self.reward = round(self.reward, 2)  # Округление вознаграждения до 2 знаков после запятой
        super().save(*args, **kwargs)  # Сохранение объекта в базу данных
=======
import hashlib
from django.db import models
from decimal import Decimal

from config import settings

class Trader(models.Model):
    id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )  # Идентификатор трейдера

    name = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Название трейдера"
    )  # Название трейдера

    commission = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0.00'), verbose_name='Комиссия трейдера (%)'
    )  # Комиссия трейдера в процентах

    is_active = models.BooleanField(
        default=True, verbose_name='Разрешение на работу трейдера'
    )  # Разрешение на работу трейдера

    allow_deposit = models.BooleanField(
        default=True, verbose_name='Разрешение работы трейдера на ввод'
    )  # Разрешение работы трейдера на ввод

    allow_withdraw = models.BooleanField(
        default=True, verbose_name='Разрешение работы трейдера на вывод'
    )  # Разрешение работы трейдера на вывод

    current_balance = models.DecimalField(
        max_digits=20, decimal_places=6, default=Decimal('0.000000'), verbose_name='Актуальный баланс трейдера'
    )  # Актуальный баланс трейдера

    frozen_balance = models.DecimalField(
        max_digits=20, decimal_places=6, default=Decimal('0.000000'), verbose_name='Замороженный баланс трейдера'
    )  # Замороженный баланс трейдера

    reward = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name='Вознаграждение трейдера', blank=True, null=True
    )  # Вознаграждение трейдера

    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата создания"
    )  # Дата и время создания записи

    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="Дата обновления"
    )  # Дата и время последнего обновления записи
>>>>>>> 8432c15 (feat: Add Trader model to the application)

    class Meta:
        verbose_name = "Трейдер"
        verbose_name_plural = "Трейдеры"
<<<<<<< HEAD

    def __str__(self):
        return f"{self.user_account.login}"


class TraderContract(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Трейдер")
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name="Направление обмена")
    min_limit = models.FloatField(verbose_name="Минимальный лимит",
                                  help_text='Минимальная сумма, от которой будет приниматься заявка')
    max_limit = models.FloatField(verbose_name="Максимальный лимит",
                                  help_text='Максимальная сумма, до которой будет приниматься заявка')
    fee = models.FloatField(default=.00, verbose_name="Комиссия трейдера (%)")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания контракта")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата последнего обновления контракта")

    class Meta:
        verbose_name = "Контракт трейдера"
        verbose_name_plural = "Контракты трейдеров"

    def __str__(self):
        return f"{self.trader} - {self.direction}"


# # Модель для настроек процента трейдера
# class Settings(models.Model):
#     # Уникальный идентификатор для каждой записи
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#
#     # Роль, для которой предназначены настройки (поставщик, торговец, трейдер)
#     class PercentSettingsRole(models.TextChoices):
#         PROVIDER = 'PROVIDER'  # Поставщик
#         MERCHANT = 'MERCHANT'  # Торговец
#         TRAIDER = 'TRAIDER'  # Трейдер
#
#     percent_settings_role = models.CharField(max_length=50, choices=PercentSettingsRole.choices,
#                                              verbose_name="Для кого настройка?")
#     country = models.CharField(max_length=255, verbose_name='Страна/Регион')
#     currency = models.CharField(max_length=255, verbose_name='Валюта')
#
#     # Метод, применяемый для настроек (например, банковский метод)
#     method = models.CharField(max_length=255, verbose_name='Метод')
#     rate = models.FloatField(default=.00, verbose_name='Курс')
#
#     # Банк, если применимо (может быть пустым)
#     bank = models.CharField(max_length=255, blank=True, null=True, verbose_name='Банк')
#
#     deposit_percent = models.FloatField(default=.0, verbose_name='Процент с депозита')
#     withdraw_percent = models.FloatField(default=.0, verbose_name='Процент с вывода')
#
#     created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
#     updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
#
#     class Meta:
#         verbose_name = "Настройки валютных курсов и процентов"
#         verbose_name_plural = "Настройки валютных курсов и процентов"
#
#     def __str__(self):
#         return f"{self.percent_settings_role} - {self.country} - {self.currency} - ({self.method})"


# # Модель для пополнений (Депозиты)
# # Можно спросить у Даррела насчёт этого
# class Deposit(models.Model):
#     id = models.UUIDField(
#         primary_key=True, default=uuid.uuid4, editable=False
#     )  # Идентификатор пополнения
#
#     trader = models.ForeignKey(
#         Trader,
#         on_delete=models.CASCADE,
#         related_name="deposits",
#         verbose_name="Трейдер"
#     )  # Трейдер, который пополняет свой депозит
#
#     amount = models.DecimalField(
#         max_digits=10, decimal_places=2, verbose_name="Сумма пополнения"
#     )  # Сумма пополнения в USDT
#
#     deposit_type = models.CharField(
#         max_length=50, choices=[("insurance", "Страховой"), ("working", "Рабочий")],
#         verbose_name="Тип депозита"
#     )  # Тип депозита (страховой или рабочий)
#
#     status = models.BooleanField(
#         default=False, verbose_name="Статус пополнения"
#     )  # Статус пополнения (закрыт или нет)
#
#     created_at = models.DateTimeField(
#         auto_now_add=True, verbose_name="Дата пополнения"
#     )  # Дата и время пополнения
#
#     class Meta:
#         verbose_name = "Пополнение трейдера"
#         verbose_name_plural = "Пополнения трейдеров"
#
#     def __str__(self):
#         return f"Deposit {self.id} for Trader {self.trader.id}"


# # Additional models
# class CredsTrader(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#
#     user_id = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Трейдер")
#     phone_id = models.ForeignKey('TraderPhone', on_delete=models.CASCADE, verbose_name='Телефон трейдера')
#
#     card_number = models.CharField(max_length=16, blank=True, null=True, verbose_name='Номер карты')
#     method = models.CharField(max_length=255, verbose_name='Метод сделки')
#     bank = models.CharField(max_length=255, blank=True, null=True, verbose_name='Банк карты')
#     holder = models.CharField(max_length=255, blank=True, null=True, verbose_name='Инициалы держателя карты')
#     status = models.BooleanField(default=False, verbose_name='Активно?')
#
#     max_op = models.IntegerField(default=10, verbose_name='Максимальное кол-во сделок в один момент')
#
#     country = models.CharField(max_length=50, verbose_name='Регион')
#     currency = models.CharField(max_length=50, verbose_name='Валюта')
#
#     created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
#     updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
#
#     class Meta:
#         verbose_name = "Сущность данных карт трейдера"
#         verbose_name_plural = "Сущность данных карт трейдера"
#
#
# # Зачем нам эта модель, если мы можем добавить любое поле в модель Trader, чтобы фильтровать их?
# class Group(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#
#     title = models.CharField(max_length=100, blank=True, null=True, verbose_name="Название")
#     status = models.BooleanField(default=False, verbose_name='Активно?')
#
#     total_raward = models.FloatField(default=.00, verbose_name='Общее кол-во вознаграждений в группе')
#
#     include_self = models.BooleanField(default=False, verbose_name='Наши трейдеры?')
#     self_limit = models.IntegerField(verbose_name='Суточный лимит на наших трейдеров')
#
#     created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
#     updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
#
#     class Meta:
#         verbose_name = "Сущность группы"
#         verbose_name_plural = "Сущность группы"
#
#
# # Можно спросить у Даррела насчёт этого
# class Provider(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#
#     group_id = models.ForeignKey(Group, on_delete=models.CASCADE, verbose_name='Группа')
#
#     provider_params = models.JSONField(verbose_name="Параметры запроса", blank=True, null=True)
#     status = models.BooleanField(default=False, verbose_name='Активно?')
#     day_limit = models.IntegerField(verbose_name='Дневной лимит')
#
#     deposit_status = models.BooleanField(default=False, verbose_name='Статус депозита')
#     withdraw_status = models.BooleanField(default=False, verbose_name='Статус вывода')
#
#     referal_id = models.CharField(max_length=255, blank=True, null=True, verbose_name='ID реферала')
#
#     min_dep_amount = models.FloatField(default=.00, verbose_name="Минимальный депозит")
#     max_dep_amount = models.FloatField(default=.00, verbose_name="Максимальный депозит")
#
#     max_with_amount = models.FloatField(default=.00, verbose_name='Максимальный вывод')
#     min_with_amount = models.FloatField(default=.00, verbose_name='Минимальный вывод')
#
#     created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
#     updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
#
#     class Meta:
#         verbose_name = "Сущность провайдера"
#         verbose_name_plural = "Сущность провайдера"
=======
    
    def save(self, *args, **kwargs):
        if self.current_balance is not None:
            self.current_balance = round(self.current_balance, 6)
        if self.frozen_balance is not None:
            self.frozen_balance = round(self.frozen_balance, 6)
        if self.reward is not None:
            self.reward = round(self.reward, 2)
        super().save(*args, **kwargs)
>>>>>>> 8432c15 (feat: Add Trader model to the application)
