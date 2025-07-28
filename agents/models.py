from django.db import models
import uuid
from UsersApp.models import UserAccounts


class Agent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_account = models.ForeignKey(
        UserAccounts,
        on_delete=models.CASCADE,
        related_name="agent",
        verbose_name="Пользователь",
    )
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    is_active = models.BooleanField(default=True, verbose_name="Активен?")
    balance = models.FloatField(default=0.00, verbose_name="Баланс агента в USDT")
    frozen_balance = models.FloatField(default=0.00, verbose_name="Замороженный баланс агента")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Агент"
        verbose_name_plural = "Агенты"

    def __str__(self) -> str:
        return f"{self.title}"

    @property
    def get_default_contract(self):
        return self.contracts.filter(is_default=True).order_by("-created_at").first()


class AgentContract(models.Model):
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, verbose_name="Агент", related_name="contracts")
    fee = models.FloatField(default=0.00, verbose_name="Комиссия агента (%)")
    is_default = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Контракт агента"
        verbose_name_plural = "Контракты агентов"

    def __str__(self) -> str:
        return f"{self.title} - {self.agent}"
