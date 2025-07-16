import logging
import uuid

from django.core.exceptions import ValidationError
from django.db import models, transaction

from MainApp.models import Banks, Currencies, Directions, Assets, Way
from UsersApp.models import UserAccounts
from agents.models import AgentContract, Agent


class Trader(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_account = models.ForeignKey(
        UserAccounts,
        on_delete=models.CASCADE,
        related_name="trader",
        verbose_name="Пользователь",
    )
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    is_active = models.BooleanField(default=True, verbose_name="Активен?")
    stopped = models.BooleanField(default=False, verbose_name="Остановлен?", help_text="Остановлен до пополнения баланса")
    balance_limit = models.FloatField(default=-5000.00, verbose_name="Лимит баланса платежки/провайдера в USDT")

    balance = models.FloatField(default=0.00, verbose_name="Баланс платежки/провайдера в USDT")
    frozen_balance = models.FloatField(default=0.00, verbose_name="Замороженный баланс платежки/провайдера")
    state_balance = models.FloatField(default=0.00, verbose_name="Страховой баланс платежки/провайдера")
    reward = models.FloatField(default=0.00, verbose_name="Вознаграждение платежки/провайдера")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    address_sent = models.URLField(null=True, blank=True, verbose_name="Callback для отправки заявки")
    address_received = models.URLField(null=True, blank=True, verbose_name="Callback для получения карт")
    callback_appeal = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback спора")
    api_platform = models.CharField(max_length=255, blank=True, null=True, verbose_name="API платежки/провайдера")
    agent = models.ForeignKey(
        Agent,
        on_delete=models.CASCADE,
        verbose_name="Агент",
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = "Платежка/Провайдер"
        verbose_name_plural = "Платежки/Провайдеры"

    def __str__(self):
        return f"{self.title}"

    def balance_control(self):
        if self.balance <= self.balance_limit and not self.stopped:
            self.stopped = True
            self.save()
            logging.warning(f"Платежка {self.title} остановлена по причине нехватки средств")
        elif self.balance > self.balance_limit and self.stopped:
            self.stopped = False
            self.save()
            logging.warning(f"Платежка {self.title} снаята с паузы средств достаточно")
        else:
            pass


class TraderDetails(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Уникальный идентификатор",
    )
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Платежка/Провайдер")
    currency = models.ForeignKey(Currencies, on_delete=models.CASCADE, verbose_name="Валюта")
    card_number = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name="Номер карты",
        help_text="Пример формата: XXXX XXXX XXXX XXXX",
    )
    fio = models.CharField(max_length=255, verbose_name="ФИО")
    phone_number = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        verbose_name="Номер телефона",
        help_text="Формат: +7XXXXXXXXXX",
    )
    is_details_active = models.BooleanField(default=True, verbose_name="Активный")
    blocked_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата блокировки")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Реквизит платежки/провайдера"
        verbose_name_plural = "Реквизиты платежки/провайдера"

    def __str__(self):
        return f"{self.id} {self.is_details_active}"


class TraderContract(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Платежка/Провайдер")
    asset = models.ForeignKey(Assets, blank=True, null=True, on_delete=models.CASCADE, verbose_name="Актив")
    ways = models.ManyToManyField(Way, related_name="trader_contracts", verbose_name="Способы перевода")
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name="Направление")
    agent_contract = models.ForeignKey(
        AgentContract, on_delete=models.CASCADE, related_name="trader_contracts", verbose_name="Контракт агента", null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания контракта")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата последнего обновления контракта")

    class Meta:
        verbose_name = "Контракт платежки/провайдера"
        verbose_name_plural = "Контракты платежки/провайдера"

    def save(self, *args, **kwargs):
        if not self.agent_contract and self.trader.agent:
            agent_contract = self.trader.agent.contracts.last()
            if agent_contract:
                self.agent_contract = agent_contract
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.trader} - {self.direction}"


class TraderContractRange(models.Model):
    contract = models.ForeignKey(
        TraderContract,
        on_delete=models.CASCADE,
        related_name="ranges",
        verbose_name="Контракт",
    )
    min_limit = models.FloatField(
        verbose_name="Минимальный лимит",
        help_text="Минимальная сумма, от которой будет приниматься заявка",
    )
    max_limit = models.FloatField(
        verbose_name="Максимальный лимит",
        help_text="Максимальная сумма, до которой будет приниматься заявка",
    )
    fee = models.FloatField(default=0.00, verbose_name="Комиссия платежки/провайдера (%)")

    class Meta:
        verbose_name = "Диапазон контракта"
        verbose_name_plural = "Диапазоны контракта"
        unique_together = (("contract", "min_limit", "max_limit"),)
        ordering = ["min_limit"]

    def __str__(self):
        return f"Диапазон {self.min_limit} - {self.max_limit} (комиссия: {self.fee}%)"

    def clean(self):
        """
        Проверяем, что минимальное значение меньше максимального.
        """
        if self.min_limit >= self.max_limit:
            raise ValidationError("Минимальный лимит должен быть меньше максимального.")

    @transaction.atomic
    def save(self, *args, **kwargs):
        """
        – Выполняется валидация и корректировка пересечений.
        – После сохранения происходит стягивание диапазонов.
        – Диапазон, в котором меняются границы (текущий), считается авторитетным.
        """
        self.full_clean()
        accuracy = self.contract.direction.give_away.asset.accuracy
        delta = 1 / (10**accuracy)
        overlapping_qs = (
            TraderContractRange.objects.filter(contract=self.contract)
            .exclude(pk=self.pk)
            .filter(min_limit__lt=self.max_limit, max_limit__gt=self.min_limit)
            .order_by("min_limit")
        )
        updated_instances = []
        new_ranges = []
        for rng in list(overlapping_qs):
            if rng.min_limit < self.min_limit and rng.max_limit > self.max_limit:
                original_max = rng.max_limit
                rng.max_limit = self.min_limit - delta
                updated_instances.append(rng)
                new_ranges.append(
                    TraderContractRange(
                        contract=rng.contract,
                        min_limit=self.max_limit + delta,
                        max_limit=original_max,
                        fee=self.fee,
                    )
                )
            elif rng.min_limit < self.min_limit < rng.max_limit:
                rng.max_limit = self.min_limit - delta
                updated_instances.append(rng)
            elif rng.min_limit < self.max_limit < rng.max_limit:
                rng.min_limit = self.max_limit + delta
                updated_instances.append(rng)
            elif self.min_limit <= rng.min_limit and self.max_limit >= rng.max_limit:
                rng.delete()
        if updated_instances:
            TraderContractRange.objects.bulk_update(updated_instances, ["min_limit", "max_limit"])
        if new_ranges:
            TraderContractRange.objects.bulk_create(new_ranges)
        super().save(*args, **kwargs)
        self._stitch_ranges(accuracy, authoritative_pk=self.pk)

    def _stitch_ranges(self, accuracy, authoritative_pk=None):
        """
        Общий метод для стягивания (stitching) диапазонов.
         – Если среди пары соседних диапазонов один является авторитетным (его pk совпадает с authoritative_pk),
           то корректируется только его сосед.
         – Если ни один диапазон не является авторитетным, корректировка производится по критерию комиссии.
        """
        delta = 1 / (10**accuracy)
        ranges = list(TraderContractRange.objects.filter(contract=self.contract).order_by("min_limit"))
        if not ranges or len(ranges) == 1:
            return
        updates = []
        for i in range(len(ranges) - 1):
            left, right = ranges[i], ranges[i + 1]
            desired_right_min = left.max_limit + delta
            if abs(right.min_limit - desired_right_min) > 1e-9:
                if authoritative_pk is not None and left.pk == authoritative_pk:
                    right.min_limit = left.max_limit + delta
                    updates.append(right)
                elif authoritative_pk is not None and right.pk == authoritative_pk:
                    left.max_limit = right.min_limit - delta
                    updates.append(left)
                elif left.fee >= right.fee:
                    left.max_limit = right.min_limit - delta
                    updates.append(left)
                else:
                    right.min_limit = left.max_limit + delta
                    updates.append(right)
        if updates:
            TraderContractRange.objects.bulk_update(updates, ["min_limit", "max_limit"])

    @transaction.atomic
    def delete(self, *args, **kwargs):
        """
        Переопределённый метод delete:
         – После удаления диапазона происходит стягивание для оставшихся диапазонов.
        """
        result = super().delete(*args, **kwargs)
        self._stitch_ranges(self.contract.direction.give_away.asset.accuracy)
        return result


class TraderBanks(models.Model):
    trader = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Платежка/Провайдер")
    name = models.CharField(max_length=64, blank=True, null=True, verbose_name="Название")
    code = models.CharField(max_length=64, verbose_name="Код банка")
    code_nspk = models.CharField(max_length=12, verbose_name="Код НСПК", blank=True, null=True)
    bik = models.CharField(max_length=12, verbose_name="БИК", blank=True, null=True)
    goatx_bank = models.ForeignKey(Banks, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Банк GOATX")

    class Meta:
        verbose_name = "Банк платежки/провайдера"
        verbose_name_plural = "Банки платежек/провайдеров"

    def __str__(self):
        return f"{self.trader.title} - {self.name}"
