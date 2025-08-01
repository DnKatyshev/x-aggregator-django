import os
import uuid
from functools import partial

from django.db import models, transaction
from django.utils import timezone
from django_celery_beat.models import PeriodicTask

from MainApp.models import Countries, Directions, StockMarkets, Way
from MerchantApp.models import Merchant
from OwnerApp.models import Owner
from TraderApp.models import Trader, TraderDetails
from UsersApp.models import UserAccounts
from django.core.exceptions import ValidationError
from MerchantApp.models import MerchantContracts
from TraderApp.models import TraderContractRange
from utils.calculate import CalcCourse
from agents.models import Agent
import logging


logger = logging.getLogger(__name__)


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

    ALLOWED_TRANSITIONS = {
        Status.PENDING: [Status.COMPLETED, Status.CANCELED],
        Status.DISPUTE: [Status.COMPLETED, Status.CANCELED],
        Status.COMPLETED: [Status.DISPUTE],
        Status.CANCELED: [Status.DISPUTE],
    }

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
    ps_id = models.CharField(max_length=255, verbose_name="ИД ордера платежки", blank=True, null=True)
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
    commission_owner = models.FloatField(
        default=0.00,
        verbose_name="Комиссия владельца",
        help_text="Комиссия за заявку в USDT",
    )
    merchant_agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="merchant_orders", blank=True, null=True)
    trader_agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="traders_orders", blank=True, null=True)
    commission_agent = models.FloatField(
        default=0.00,
        verbose_name="Комиссия агента",
        help_text="Комиссия за заявку в USDT",
    )
    commission_merchant_agent = models.FloatField(
        default=0.00,
        verbose_name="Комиссия агента мерча",
        help_text="Комиссия за заявку в USDT",
    )
    commission_trader_agent = models.FloatField(
        default=0.00,
        verbose_name="Комиссия агента платежки",
        help_text="Комиссия за заявку в USDT",
    )

    merchant_deadline = models.PositiveSmallIntegerField(default=15, verbose_name="Время для мерчанта (в минутах)")
    trader_deadline = models.PositiveSmallIntegerField(default=30, verbose_name="Общее время жизни заявки (в минутах)")
    merchant_task_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="ID задачи для мерчанта")
    trader_task_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="ID задачи для платежки/провайдера")
    check_status_url = models.CharField(max_length=511, blank=True, null=True, verbose_name="URL для проверки статуса")
    way = models.ForeignKey(Way, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Способ перевода")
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

    def _validate_transition(self, new_status):
        if new_status == self.status and new_status != Orders.Status.PENDING and (timezone.now() - self.updated_at).total_seconds() > 1:
            print(new_status, self.status)
            logger.info(f"Транзакция не разрешана из {self.status} в {new_status}")
            # ничего не должно произойти
            return False
        allowed = self.ALLOWED_TRANSITIONS.get(self.status, [])
        if new_status not in allowed and new_status != Orders.Status.PENDING and (timezone.now() - self.updated_at).total_seconds() > 1:
            raise ValidationError(f"Invalid status transition: {self.status} → {new_status}")
        return True

    def _get_owner(self):
        try:
            return Owner.objects.get()
        except Owner.DoesNotExist:
            return None

    def _adjust_balances(self, decrease_fields: dict, increase_fields: dict):
        # защита от отрицательного баланса
        for obj, (field, amount) in decrease_fields.items():
            if field == "frozen_balance" and getattr(obj, field) < amount:
                raise ValidationError(f"Insufficient balance on {obj}, {getattr(obj, field), amount} ")
        # вычитаем
        for obj, (field, amount) in decrease_fields.items():
            logger.info(f"reduced {obj, field, getattr(obj, field) - amount}")
            setattr(obj, field, getattr(obj, field) - amount)
            obj.save()
        # прибавляем
        for obj, (field, amount) in increase_fields.items():
            logger.info(f"increased {obj, field, getattr(obj, field) - amount}")
            setattr(obj, field, getattr(obj, field) + amount)
            obj.save()

    @transaction.atomic
    def completed(self):
        """
        Списание средств платежки, зачисление средств мерчанту и начисления вознаграждений
        :return:
        """
        if self._validate_transition(self.Status.COMPLETED) == False:
            return
        self._adjust_balances(
            {self.trader: ("frozen_balance", self.outgoing_amount + self.commission)},
            {self.trader: ("balance", self.commission_trader), self.merchant: ("balance", self.outgoing_amount)},
        )
        if owner := self._get_owner():
            self._adjust_balances({}, {owner: ("balance", self.commission_owner)})
        if merchant_agent := self.merchant_agent:
            self._adjust_balances({}, {merchant_agent: ("balance", self.commission_merchant_agent)})
        if trader_agent := self.trader_agent:
            self._adjust_balances({}, {trader_agent: ("balance", self.commission_trader_agent)})

        self.status = self.Status.COMPLETED
        self.save()
        create_balance_operations_on_complete(self)

    @transaction.atomic
    def canceled(self):
        """
        Зачисление средств замороженых обратно трейдеру по сделке
        :return:
        """
        if self._validate_transition(self.Status.CANCELED) == False:
            return

        if self.status == self.Status.COMPLETED:
            self._adjust_balances(
                {self.merchant: ("balance", self.outgoing_amount), self.trader: ("balance", self.commission_trader)},
                {self.trader: ("frozen_balance", self.outgoing_amount + self.commission)},
            )
            create_merchant_withdraw_balance_operation(self)
            create_trader_withdraw_commision_balance_operation(self)
            owner = self._get_owner()
            if owner:
                self._adjust_balances({owner: ("balance", self.commission_owner)}, {})
                create_owner_withdraw_balance_operation(self, owner)
        else:
            # Otherwise just unfreeze trader balance
            self._adjust_balances(
                {self.trader: ("frozen_balance", self.outgoing_amount + self.commission)},
                {self.trader: ("balance", self.outgoing_amount + self.commission)},
            )
        self.status = self.Status.CANCELED
        self.save()
        create_balance_operations_on_cancel(self)

    @transaction.atomic
    def pending(self):
        """
        Заморозка средств платежки по сделке
        :return:
        """

        if self._validate_transition(self.Status.PENDING) == False:
            logger.info("self._validate_transition(self.Status.PENDING) == False")
            return

        self._adjust_balances(
            {self.trader: ("balance", self.outgoing_amount + self.commission)},
            {self.trader: ("frozen_balance", self.outgoing_amount + self.commission)},
        )
        self.status = self.Status.PENDING
        self.save()
        create_balance_operations_on_pending(self)

    @transaction.atomic
    def dispute(self):
        """
        Заморозка средств платежки при споре
        :return:
        """
        appeal = self.appeals.filter(status="pending").last()
        if appeal is None:
            return

        if self._validate_transition(self.Status.DISPUTE) == False:
            return

        if self.status == self.Status.COMPLETED:
            self._adjust_balances({self.merchant: ("balance", self.outgoing_amount), self.trader: ("balance", self.commission_trader)}, {})
            create_merchant_withdraw_balance_operation(self)
            create_trader_withdraw_commision_balance_operation(self)
            if owner := self._get_owner():
                self._adjust_balances({owner: ("balance", self.commission_owner)}, {})
                create_owner_withdraw_balance_operation(self, owner)
            if merchant_agent := self.merchant_agent:
                self._adjust_balances({merchant_agent: ("balance", self.commission_merchant_agent)}, {})
                create_merchant_agent_withdraw(self)
            if trader_agent := self.trader_agent:
                self._adjust_balances({trader_agent: ("balance", self.commission_trader_agent)}, {})
                create_trader_agent_withdraw(self)
        else:
            self._adjust_balances({self.trader: ("balance", self.outgoing_amount + self.commission)}, {})
            create_trader_withdraw_balance_operation(self)

        self._adjust_balances(
            {},
            {self.trader: ("frozen_balance", self.outgoing_amount + self.commission)},
        )
        create_trader_frozen_balance_operation(self)
        self.status = self.Status.DISPUTE
        self.save()

    @transaction.atomic
    def revoke_status_checker(self):
        periodic_task = PeriodicTask.objects.filter(name=f"check_order_status_{self.id!s}").first()
        if periodic_task is None:
            return
        periodic_task.enabled = True
        periodic_task.expires = timezone.now()
        periodic_task.save()

    def recount_amounts(self, incoming_amount):
        order = self
        order.og_amount = order.incoming_amount
        order.incoming_amount = incoming_amount
        order.save()

        og_amount = order.og_amount
        og_outgoing_amount = order.outgoing_amount
        og_commission = order.commission
        og_commission_trader = order.commission_trader

        merchant_contract = MerchantContracts.objects.filter(merchant=order.merchant, direction=order.direction).first()
        selected_range = (
            TraderContractRange.objects.filter(
                contract__trader=order.trader,
                contract__direction=order.direction,
                min_limit__lte=order.incoming_amount,
                max_limit__gte=order.incoming_amount,
            )
            .order_by("fee")
            .first()
        )
        outgoing, abs_fee = CalcCourse._basic_calc(
            order.rate,
            order.incoming_amount,
            merchant_contract.fee,
            order.rate > 1,
        )
        order.outgoing_amount = outgoing
        order.commission = abs_fee
        order.commission_trader = abs_fee * selected_range.fee * 0.1

        if (og_outgoing_amount + og_commission) > (order.outgoing_amount + order.commission):
            diff = (og_outgoing_amount + og_commission) - (order.outgoing_amount + order.commission)
            order.trader.frozen_balance -= diff
            order.balance_operations.create(
                user=order.trader.user_account,
                sum=diff,
                amount_before=order.trader.frozen_balance,
                amount_after=order.trader.frozen_balance - diff,
                type=BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW,
            )
            order.trader.balance += diff
            order.balance_operations.create(
                user=order.trader.user_account,
                sum=diff,
                amount_before=order.trader.balance,
                amount_after=order.trader.balance + diff,
                type=BalanceOperation.Type.TRADER_DEPOSIT,
            )
            order.trader.save()
        elif (og_outgoing_amount + og_commission) < (order.outgoing_amount + order.commission):
            diff = (order.outgoing_amount + order.commission) - (og_outgoing_amount + og_commission)
            order.trader.frozen_balance += diff
            order.balance_operations.create(
                user=order.trader.user_account,
                sum=diff,
                amount_before=order.trader.frozen_balance,
                amount_after=order.trader.frozen_balance + diff,
                type=BalanceOperation.Type.BALANCE_FREEZE,
            )
            order.trader.balance -= diff
            order.balance_operations.create(
                user=order.trader.user_account,
                sum=diff,
                amount_before=order.trader.balance,
                amount_after=order.trader.balance - diff,
                type=BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
            )
            order.trader.save()

        order.save()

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
        self.trader.balance_control()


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


class WithdrawOwner(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, verbose_name="Владелец")
    wallet_address = models.CharField(max_length=255, verbose_name="Адрес кошелька", help_text="Адрес куда выводить")
    amount = models.FloatField(verbose_name="Сумма")
    status = models.BooleanField(default=False, verbose_name="Статус")
    comment = models.TextField(blank=True, null=True, verbose_name="Комментарий")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Вывод средств владельца"
        verbose_name_plural = "Выводы средств владельца"

    def __str__(self):
        return f"{self.owner}"

    def freeze(self, balance):
        self.owner.frozen_balance += balance
        self.owner.balance -= balance
        self.owner.save()

    def approve(self, balance):
        self.owner.frozen_balance -= balance
        self.owner.save()


class WithdrawAgent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, verbose_name="Агент")
    wallet_address = models.CharField(max_length=255, verbose_name="Адрес кошелька", help_text="Адрес куда выводить")
    amount = models.FloatField(verbose_name="Сумма")
    status = models.BooleanField(default=False, verbose_name="Статус")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Вывод средств агенту"
        verbose_name_plural = "Выводы средств агентов"

    def __str__(self):
        return f"{self.id} - {self.agent}"

    def freeze(self, balance):
        self.agent.frozen_balance += balance
        self.agent.balance -= balance
        self.agent.save()

    def approve(self, balance):
        self.agent.frozen_balance -= balance
        self.agent.save()


class BalanceOperation(models.Model):
    class Type(models.TextChoices):
        MERCHANT_DEPOSIT = ("merchant_deposit", "Зачисление средств мерчанту")
        MERCHANT_WITHDRAW = ("merchant_withdraw", "списание средств с баланса мерчанта")
        TRADER_DEPOSIT = ("trader_deposit", "Зачисление средств трейдеру")
        PLATFORM_FEE = ("platform_fee", "Начисление комиссии платформе")
        FROZEN_BALANCE_REFUND = ("frozen_balance_refund", "Зачисление средств замороженых обратно трейдеру по сделке")
        FROZEN_BALANCE_WITHDRAW = ("frozen_balance_withdraw", "Списание замороженного баланса платежки")
        TRADER_BALANCE_WITHDRAW = ("trader_balance_withdraw", "списание средств с основного баланса платежки")
        BALANCE_FREEZE = ("balance_freeze", "зачисление средств на замороженный баланс платежки")
        TRADER_REWARD = ("trader_reward", "начисление вознаграждения платежки")
        OWNER_REWARD = ("owner_reward", "начисление вознаграждения платформе")
        OWNER_WITHDRAW = ("owner_withdraw", "списание средств с баланса платформы")
        MERCHANT_AGENT_REWARD = ("merchant_agent_reward", "начисление вознаграждения агенту мерчанта")
        TRADER_AGENT_REWARD = ("trader_agent_reward", "начисление вознаграждения агенту платежки")
        MERCHANT_AGENT_WITHDRAW = ("merchant_agent_withdraw", "списание средств с баланса агента мерчанта")
        TRADER_AGENT_WITHDRAW = ("trader_agent_withdraw", "списание средств с баланса агента платежки")

    order = models.ForeignKey(Orders, on_delete=models.CASCADE, related_name="balance_operations")
    user = models.ForeignKey(UserAccounts, on_delete=models.CASCADE, related_name="balance_operations")
    sum = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    amount_before = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    amount_after = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    type = models.CharField(max_length=50, choices=Type.choices, verbose_name="Статус заявки")


def create_merchant_withdraw_balance_operation(order):
    return order.balance_operations.create(
        user=order.merchant.user_account,
        sum=order.outgoing_amount,
        amount_before=order.merchant.balance + order.outgoing_amount,
        amount_after=order.merchant.balance,
        type=BalanceOperation.Type.MERCHANT_WITHDRAW,
    )


def create_owner_withdraw_balance_operation(order, owner):
    return order.balance_operations.create(
        user=owner.user_account,
        sum=order.commission_owner,
        amount_before=owner.balance,
        amount_after=owner.balance - order.commission_owner,
        type=BalanceOperation.Type.OWNER_WITHDRAW,
    )


def create_trader_withdraw_balance_operation(order):
    return order.balance_operations.create(
        user=order.trader.user_account,
        sum=order.outgoing_amount + order.commission,
        amount_before=order.trader.balance + order.outgoing_amount + order.commission,
        amount_after=order.trader.balance,
        type=BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
    )


def create_trader_withdraw_commision_balance_operation(order):
    return order.balance_operations.create(
        user=order.trader.user_account,
        sum=order.commission_trader,
        amount_before=order.trader.balance + order.commission_trader,
        amount_after=order.trader.balance,
        type=BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
    )


def create_trader_frozen_balance_operation(order):
    return order.balance_operations.create(
        user=order.trader.user_account,
        sum=order.outgoing_amount + order.commission,
        amount_before=order.trader.frozen_balance - order.outgoing_amount - order.commission,
        amount_after=order.trader.frozen_balance,
        type=BalanceOperation.Type.BALANCE_FREEZE,
    )


def create_balance_operations_on_complete(order):
    from .utils.order_payment_utils import round4

    trader = order.trader
    merchant = order.merchant
    owner = Owner.objects.first()
    total_trader_deduction = order.outgoing_amount + order.commission
    balance_operations = [
        {
            "type": BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW,
            "user": trader.user_account,
            "sum": round4(total_trader_deduction),
            "amount_before": round4(trader.frozen_balance + total_trader_deduction),
            "amount_after": round4(trader.frozen_balance),
        },
        {
            "type": BalanceOperation.Type.TRADER_REWARD,
            "user": trader.user_account,
            "sum": round4(order.commission_trader),
            "amount_before": round4(trader.balance - order.commission_trader),
            "amount_after": round4(trader.balance),
        },
        {
            "type": BalanceOperation.Type.MERCHANT_DEPOSIT,
            "user": merchant.user_account,
            "sum": round4(order.outgoing_amount),
            "amount_before": round4(merchant.balance - order.outgoing_amount),
            "amount_after": round4(merchant.balance),
        },
        *(
            [
                {
                    "type": BalanceOperation.Type.OWNER_REWARD,
                    "user": owner.user_account,
                    "sum": round4(order.commission_owner),
                    "amount_before": round4(owner.balance - order.commission_owner),
                    "amount_after": round4(owner.balance),
                }
            ]
            if owner
            else []
        ),
        *(
            [
                {
                    "type": BalanceOperation.Type.MERCHANT_AGENT_REWARD,
                    "user": order.merchant_agent.user_account,
                    "sum": round4(order.commission_merchant_agent),
                    "amount_before": round4(order.merchant_agent.balance - order.commission_merchant_agent),
                    "amount_after": round4(order.merchant_agent.balance),
                }
            ]
            if order.merchant_agent
            else []
        ),
        *(
            [
                {
                    "type": BalanceOperation.Type.TRADER_AGENT_REWARD,
                    "user": order.trader_agent.user_account,
                    "sum": round4(order.commission_trader_agent),
                    "amount_before": round4(order.trader_agent.balance - order.commission_trader_agent),
                    "amount_after": round4(order.trader_agent.balance),
                }
            ]
            if order.trader_agent
            else []
        ),
    ]
    operation_objects = [BalanceOperation(order=order, **operation_data) for operation_data in balance_operations]
    if operation_objects:
        BalanceOperation.objects.bulk_create(operation_objects)


def create_balance_operations_on_cancel(order):
    from .utils.order_payment_utils import round4

    trader = order.trader
    total_trader_deduction = order.outgoing_amount + order.commission
    balance_operations = [
        {
            "type": BalanceOperation.Type.FROZEN_BALANCE_REFUND,
            "user": trader.user_account,
            "sum": round4(total_trader_deduction),
            "amount_before": round4(trader.frozen_balance + total_trader_deduction),
            "amount_after": round4(trader.frozen_balance),
        },
        {
            "type": BalanceOperation.Type.TRADER_DEPOSIT,
            "user": trader.user_account,
            "sum": round4(total_trader_deduction),
            "amount_before": round4(trader.balance - total_trader_deduction),
            "amount_after": round4(trader.balance),
        },
    ]
    operation_objects = [BalanceOperation(order=order, **operation_data) for operation_data in balance_operations]
    if operation_objects:
        BalanceOperation.objects.bulk_create(operation_objects)


def create_balance_operations_on_pending(order):
    from .utils.order_payment_utils import round4

    trader = order.trader
    total_trader_deduction = order.outgoing_amount + order.commission
    balance_operations = [
        {
            "type": BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
            "user": trader.user_account,
            "sum": round4(total_trader_deduction),
            "amount_before": round4(trader.balance + total_trader_deduction),
            "amount_after": round4(trader.balance),
        },
        {
            "type": BalanceOperation.Type.BALANCE_FREEZE,
            "user": trader.user_account,
            "sum": round4(total_trader_deduction),
            "amount_before": round4(trader.frozen_balance - total_trader_deduction),
            "amount_after": round4(trader.frozen_balance),
        },
    ]
    operation_objects = [BalanceOperation(order=order, **operation_data) for operation_data in balance_operations]
    if operation_objects:
        BalanceOperation.objects.bulk_create(operation_objects)


def create_merchant_agent_withdraw(order):
    from .utils import round4

    return BalanceOperation.objects.create(
        order=order,
        type=BalanceOperation.Type.MERCHANT_AGENT_WITHDRAW,
        user=order.merchant_agent.user_account,
        sum=round4(order.commission_merchant_agent),
        amount_before=round4(order.merchant_agent.balance + order.commission_merchant_agent),
        amount_after=round4(order.merchant_agent.balance),
    )


def create_trader_agent_withdraw(order):
    from .utils import round4

    return BalanceOperation.objects.create(
        order=order,
        type=BalanceOperation.Type.TRADER_AGENT_WITHDRAW,
        user=order.trader_agent.user_account,
        sum=round4(order.commission_trader_agent),
        amount_before=round4(order.trader_agent.balance + order.commission_trader_agent),
        amount_after=round4(order.trader_agent.balance),
    )
