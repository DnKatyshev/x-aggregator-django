from typing import Iterable
import uuid

from django.db import models

from MainApp.models import Assets, Directions, StockMarkets, Way, Banks
from UsersApp.models import UserAccounts
from agents.models import AgentContract, Agent


class Merchant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_account = models.ForeignKey(
        UserAccounts,
        on_delete=models.CASCADE,
        related_name="merchant",
        verbose_name="Пользователь",
    )
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    balance = models.FloatField(default=0.00, verbose_name="Баланс в USDT")
    frozen_balance = models.FloatField(default=0.00, verbose_name="Замороженный баланс в USDT")
    is_active = models.BooleanField(default=False, verbose_name="Активен?")
    callback = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback")
    callback_order = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback заявки")
    callback_appeal = models.CharField(max_length=255, blank=True, null=True, verbose_name="Callback спора")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    return_url = models.URLField("Ссылка для возврата клиента", blank=True, null=True)
    agent = models.ForeignKey(
        Agent,
        on_delete=models.CASCADE,
        verbose_name="Агент",
        blank=True,
        null=True,
    )

    def __str__(self):
        return f"{self.title}"

    class Meta:
        verbose_name = "Мерчант"
        verbose_name_plural = "Мерчанты"


class MerchantContracts(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.CASCADE,
        verbose_name="Мерчант",
        related_name="contracts",
    )
    stock_market = models.ForeignKey(StockMarkets, on_delete=models.CASCADE, verbose_name="Биржа")
    asset = models.ForeignKey(Assets, blank=True, null=True, on_delete=models.CASCADE, verbose_name="Актив")
    ways = models.ManyToManyField(Way, related_name="merchant_contracts", verbose_name="Способы перевода")
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name="Направление")
    fee = models.FloatField(default=0.00, verbose_name="Комиссия")
    min_amount = models.FloatField(default=0.00, verbose_name="Минимальная сумма")
    max_amount = models.FloatField(default=0.00, verbose_name="Максимальная сумма")
    sla = models.IntegerField(
        default=15,
        verbose_name="Время на пополнение",
        help_text="Время за которое клиент должен пополнить",
    )
    lifetime_order = models.IntegerField(default=30, verbose_name="Время жизни заявки")
    amount_up = models.BooleanField(
        default=False, verbose_name="Увеличение суммы", help_text="Разрешить увеличивать входящую сумму на +1 для повторного поиска реквезитов"
    )
    agent_contract = models.ForeignKey(
        AgentContract, on_delete=models.CASCADE, related_name="merchant_contracts", verbose_name="Контракт агента", null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Контракт мерчанта"
        verbose_name_plural = "Контракты мерчантов"

    def save(self, *args, **kwargs):
        if not self.agent_contract and self.merchant.agent:
            if agent_contract := self.merchant.agent.get_default_contract:
                self.agent_contract = agent_contract
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.merchant} {self.direction}"


class MerchantBanks(models.Model):
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name="мерчант")
    name = models.CharField(max_length=64, blank=True, null=True, verbose_name="Название")
    code = models.CharField(max_length=64, verbose_name="Код банка")
    code_nspk = models.CharField(max_length=12, verbose_name="Код НСПК", blank=True, null=True)
    bik = models.CharField(max_length=12, verbose_name="БИК", blank=True, null=True)
    goatx_bank = models.ForeignKey(Banks, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Банк GOATX")

    class Meta:
        verbose_name = "Банк мерчанта"
        verbose_name_plural = "Банки мерчантов"

    def __str__(self):
        return f"{self.merchant.title} - {self.name}"
