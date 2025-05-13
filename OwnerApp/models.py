import uuid

from django.db import models

from UsersApp.models import UserAccounts


class Owner(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_account = models.ForeignKey(
        UserAccounts,
        on_delete=models.CASCADE,
        related_name="owner",
        verbose_name="Пользователь",
    )
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    balance = models.FloatField(default=0.00, verbose_name="Баланс в USDT")
    frozen_balance = models.FloatField(default=0.00, verbose_name="Замороженный баланс в USDT")

    def __str__(self):
        return f"{self.title}"

    class Meta:
        verbose_name = "Владелец"
        verbose_name_plural = "Владелец"
