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


class AgentContract(models.Model):
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, verbose_name="Агент")
    fee = models.FloatField(default=0.00, verbose_name="Комиссия агента (%)")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Контракт агента"
        verbose_name_plural = "Контракты агентов"

    def __str__(self) -> str:
        return f"{self.title} - {self.agent}"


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
