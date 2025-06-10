import uuid

from django.db import models

from MainApp.models import Countries, Directions, StockMarkets
from MerchantApp.models import Merchant
from OwnerApp.models import Owner
from TraderApp.models import Trader, TraderDetails
from UsersApp.models import UserAccounts
from django.db import transaction
import os
from functools import partial


def upload_path(instance, filename, folder=None):
    filename_base, ext = os.path.splitext(filename)
    code = instance.name if hasattr(instance, "name") else instance.code if hasattr(instance, "code") else instance.id
    return os.path.join(folder, f"{code}{ext}")


upload_path_screenshots = partial(upload_path, folder="screenshots")


class Orders(models.Model):
    class Status(models.TextChoices):
        PENDING = ("pending", "⚪ новая")
        COMPLETED = ("confirmed", "✅ завершено")
        DISPUTE = ("dispute", "📢 спор")
        CANCELED = ("canceled", "🔴 отменено")
        # ERROR = ("error", "⭕ ошибка")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name="Направление")
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name="Мерчант")
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Платежка/Провайдер", blank=True, null=True)
    requisite = models.ForeignKey(
        TraderDetails,
        on_delete=models.CASCADE,
        verbose_name="Реквизиты",
        blank=True,
        null=True,
    )
    incoming_amount = models.FloatField(verbose_name="Резерв входящей валюты")
    og_amount = models.FloatField(verbose_name="Изначальный резерв входящей валюты", default=0)
    outgoing_amount = models.FloatField(verbose_name="Резерв исходящей валюты")
    country = models.ForeignKey(Countries, on_delete=models.CASCADE, blank=True, verbose_name="Страна")
    status = models.CharField(
        max_length=50,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус заявки",
    )
    rate = models.FloatField(default=0.00, verbose_name="Курс")
    stock_market = models.ForeignKey(StockMarkets, on_delete=models.CASCADE, verbose_name="Биржа")
    invid = models.CharField(max_length=255, verbose_name="ИД ордера мерчанта", blank=True, null=True)
    card = models.CharField(
        max_length=255,
        verbose_name="Номер карты",
        blank=True,
        null=True,
        help_text="Клиентская карта",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    commission = models.FloatField(
        default=0.00,
        verbose_name="Общая комиссия",
        help_text="Общая комиссия за заявку в USDT",
    )
    commission_trader = models.FloatField(
        default=0.00,
        verbose_name="Комиссия платежки/провайдера",
        help_text="Комиссия за заявку в USDT",
    )
    commission_agent = models.FloatField(
        default=0.00,
        verbose_name="Комиссия агента",
        blank=True,
        null=True,
        help_text="Комиссия за заявку в USDT",
    )
    commission_owner = models.FloatField(
        default=0.00,
        verbose_name="Комиссия владельца",
        help_text="Комиссия за заявку в USDT",
    )
    merchant_deadline = models.PositiveSmallIntegerField(default=15, verbose_name="Время для мерчанта (в минутах)")
    trader_deadline = models.PositiveSmallIntegerField(default=30, verbose_name="Общее время жизни заявки (в минутах)")
    merchant_task_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="ID задачи для мерчанта")
    trader_task_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="ID задачи для платежки/провайдера")

    # Новое поле для пути к скриншоту оплаты
    screenshot = models.ImageField(
        upload_to=upload_path_screenshots,
        blank=True,
        null=True,
        verbose_name="Путь к скриншоту оплаты",
        help_text="Загрузите скриншот подтверждения оплаты",
    )

    class Meta:
        verbose_name = "Заявка на обмен"
        verbose_name_plural = "Заявки на обмен"

    def __str__(self):
        return f"{self.incoming_amount} {self.direction.give_away.name} 🡆 {self.outgoing_amount} {self.direction.receive.name}"

    def completed(self):
        """
        Списание средств платежки, зачисление средств мерчанту и начисления вознаграждений
        :return:
        """
        if self.status == self.Status.COMPLETED:
            return
        with transaction.atomic():
            self.trader.frozen_balance -= self.outgoing_amount + self.commission
            self.trader.reward += self.commission_trader
            self.trader.save()
            self.merchant.balance += self.outgoing_amount
            self.merchant.save()
            # self.agant.reward += self.commission_agent
            # self.agant.save()
            if owner := Owner.objects.filter().first():
                owner.balance += self.commission_owner
                owner.save()
            self.status = self.Status.COMPLETED
            self.save()

    def canceled(self):
        """
        Зачисление средств замороженых обратно трейдеру по сделке
        :return:
        """
        if self.status == self.Status.CANCELED:
            return
        with transaction.atomic():
            self.trader.frozen_balance -= self.outgoing_amount + self.commission
            self.trader.balance += self.outgoing_amount + self.commission
            self.trader.save()
            self.status = self.Status.CANCELED
            self.save()

    def pending(self):
        """
        Заморозка средств платежки по сделке
        :return:
        """
        if self.status == self.Status.PENDING:
            return
        with transaction.atomic():
            self.trader.balance -= self.outgoing_amount + self.commission
            self.trader.frozen_balance += self.outgoing_amount + self.commission
            self.trader.save()
            self.status = self.Status.PENDING
            self.save()

    def dispute(self):
        """
        Заморозка средств платежки при споре
        :return:
        """
        if self.status == self.Status.DISPUTE:
            return
        with transaction.atomic():
            self.trader.balance -= self.outgoing_amount + self.commission
            self.trader.frozen_balance += self.outgoing_amount + self.commission
            self.trader.save()
            self.status = self.Status.DISPUTE
            self.save()

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if not self.og_amount:
                self.og_amount = self.incoming_amount
            super().save(*args, **kwargs)


class Deposit(models.Model):
    dep_choices = [("insurance", "Страховой"), ("working", "Рабочий")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trader = models.ForeignKey(
        Trader,
        on_delete=models.CASCADE,
        related_name="deposits",
        verbose_name="Платежка/Провайдер",
    )
    amount = models.FloatField(default=0.00, verbose_name="Сумма пополнения USDT")
    wallet_address = models.CharField(max_length=255, verbose_name="Адрес кошелька")
    deposit_type = models.CharField(max_length=50, choices=dep_choices, verbose_name="Тип депозита")
    status = models.BooleanField(default=False, verbose_name="Статус")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата пополнения")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Пополнение платежки/провайдера"
        verbose_name_plural = "Пополнения платежки/провайдера"

    def __str__(self):
        return f"{self.id} - {self.status} - {self.trader}"

    def receive(self):
        self.status = True
        self.save()
        match self.deposit_type:
            case "working":
                self.trader.balance += self.amount
            case "insurance":
                self.trader.state_balance += self.amount
        self.trader.save()


class Withdraw(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name="Мерчант")
    wallet_address = models.CharField(max_length=255, verbose_name="Адрес кошелька", help_text="Адрес куда выводить")
    amount = models.FloatField(verbose_name="Сумма")
    status = models.BooleanField(default=False, verbose_name="Статус")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Вывод средств мерчанта"
        verbose_name_plural = "Выводы средств мерчантов"

    def __str__(self):
        return f"{self.id} - {self.merchant}"

    def freeze(self, balance):
        self.merchant.frozen_balance += balance
        self.merchant.balance -= balance
        self.merchant.save()

    def approve(self, balance):
        self.merchant.frozen_balance -= balance
        self.merchant.save()


class BalanceOperation(models.Model):
    class Type(models.TextChoices):
        MERCHANT_DEPOSIT = ("merchant_deposit", "Зачисление средств мерчанту")
        PLATFORM_FEE = ("platform_fee", "Начисление комиссии платформе")
        FROZEN_BALANCE_WITHDRAW = ("frozen_balance_withdraw", "Списание замороженного баланса")
        FROZEN_BALANCE_REFUND = ("frozen_balance_refund", "Зачисление средств замороженых обратно трейдеру по сделке")
        BALANCE_FREEZE = ("balance_freeze", "Заморозка баланса при старте ордера")
        TRADER_REWARD = ("trader_reward", "начисление вознаграждения трейдера")
        OWNER_REWARD = ("owner_reward", "начисление вознаграждения платформе")

    order = models.ForeignKey(Orders, on_delete=models.CASCADE, related_name="balance_operations")
    user = models.ForeignKey(UserAccounts, on_delete=models.CASCADE, related_name="balance_operations")
    sum = models.IntegerField(default=0)
    amount_before = models.IntegerField(default=0)
    amount_after = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    type = models.CharField(max_length=50, choices=Type.choices, verbose_name="Статус заявки")
