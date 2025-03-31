import uuid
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

    class Meta:
        verbose_name = "Трейдер"
        verbose_name_plural = "Трейдеры"
    
    def save(self, *args, **kwargs):
        if self.current_balance is not None:
            self.current_balance = round(self.current_balance, 6)
        if self.frozen_balance is not None:
            self.frozen_balance = round(self.frozen_balance, 6)
        if self.reward is not None:
            self.reward = round(self.reward, 2)
        super().save(*args, **kwargs)
