from django.db import models

from MerchantApp.models import Merchant
from TraderApp.models import Trader


class TelegramUser(models.Model):
    user_id = models.BigIntegerField(unique=True)
    username = models.CharField(max_length=255, blank=True, null=True)
    first_name = models.CharField(max_length=255, blank=True, null=True)
    last_name = models.CharField(max_length=255, blank=True, null=True)
    is_bot = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.username or str(self.user_id)


class TelegramGroup(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    title = models.CharField(max_length=255)
    users = models.ManyToManyField(TelegramUser, related_name="telegram_groups", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    login = models.CharField(max_length=255, null=True, blank=True)
    api_key = models.CharField(max_length=255, null=True, blank=True)
    is_support = models.BooleanField(default=False)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name="telegram_groups", verbose_name="Мерчант", null=True, blank=True)
    provider = models.ForeignKey(Trader, on_delete=models.CASCADE, related_name="telegram_groups", verbose_name="Трейдер", null=True, blank=True)

    def __str__(self):
        return self.title


class MessageTemplate(models.Model):
    group = models.ForeignKey(TelegramGroup, on_delete=models.CASCADE, related_name="templates")
    template_name = models.CharField(max_length=255)
    template_content = models.TextField()
    start_exp = models.CharField(max_length=255, blank=True, null=True)
    end_exp = models.CharField(max_length=255, blank=True, null=True)
    start_status_exp = models.CharField(max_length=255, blank=True, null=True)
    end_status_exp = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"{self.template_name} ({self.group.chat_id})"
