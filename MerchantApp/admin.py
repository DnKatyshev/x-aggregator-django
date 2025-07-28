from typing import Any
from django.contrib import admin, messages
from django.db.models.query import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html
from django.utils.timezone import localtime

from custom_admin.sites import custom_admin_site
from MerchantApp.models import Merchant, MerchantContracts, MerchantBanks
from UsersApp.models import UserAccounts, UserGroup
from utils.calculate import CalcCourse


@admin.register(Merchant, site=custom_admin_site)
class MerchantAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "user_account",
        "title",
        "balance",
        "is_active",
        "created_at",
        "updated_at",
    ]
    list_filter = ["is_active"]
    search_fields = ["id", "user_account__username", "title"]
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Основная информация", {"fields": ("title", "user_account", "is_active", "agent")}),
        (
            "Баланс мерчанта",
            {"fields": (("balance", "frozen_balance"),), "classes": ("collapse",)},
        ),
        (
            "Callbacks",
            {
                "fields": ("callback", "callback_order", "callback_appeal"),
                "classes": ("collapse",),
            },
        ),
        ("Временные метки", {"fields": ("created_at", "updated_at")}),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            try:
                ua = request.user
            except UserAccounts.DoesNotExist:
                return qs.none()
            return qs.filter(user_account=ua)
        if request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            agent = request.user.agent.last()
            return qs.filter(agent=agent) if agent else qs.none()
        return qs


@admin.register(MerchantContracts, site=custom_admin_site)
class MerchantContractsAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "merchant",
        "stock_market",
        "direction",
        "fee",
        "min_a",
        "max_a",
        "ttl",
        "timestamps",
    ]
    list_filter = ["merchant", "ways__name"]
    search_fields = [
        "id",
        "merchant__title",
        "stock_market__name",
        "direction__give_away__name",
        "direction__receive__name",
        "min_amount",
        "max_amount",
    ]
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "merchant",
                    "stock_market",
                    "ways",
                    "asset",
                    "direction",
                    "min_amount",
                    "max_amount",
                    "fee",
                    "agent_contract",
                )
            },
        ),
        ("Дополнительный функционал", {"fields": ("amount_up",)}),
        (
            "Время жизни заявки",
            {"fields": ("sla", "lifetime_order"), "classes": ("collapse",)},
        ),
        (
            "Технические данные",
            {"fields": ("id", "created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )

    actions = ["calculate_action"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            agent = request.user.agent.last()
            return qs.filter(agent_contract__agent=agent) if agent else qs.none()
        return qs

    def min_a(self, obj):
        readable = obj.asset.readable if obj.asset.readable else ""
        return format_html(f"{obj.min_amount} {readable}")

    min_a.short_description = "Мин 💰"
    min_a.admin_order_field = "min_amount"

    def max_a(self, obj):
        readable = obj.asset.readable if obj.asset.readable else ""
        return format_html(f"{obj.max_amount} {readable}")

    max_a.short_description = "Макс 💰"
    max_a.admin_order_field = "max_amount"

    def timestamps(self, obj):
        return format_html(f"{localtime(obj.created_at).strftime('%d.%m.%Y %H:%M')}<br>{localtime(obj.updated_at).strftime('%d.%m.%Y %H:%M')}")

    timestamps.short_description = "Создано / Обновлено"
    timestamps.admin_order_field = "created_at"

    def ttl(self, obj):
        return format_html(f"{obj.sla} / {obj.lifetime_order}")

    ttl.short_description = "🕛 Клиента / Заявки"
    ttl.admin_order_field = "sla"

    @admin.action(description="Выполнить расчет (тестовая)")
    def calculate_action(self, request, queryset):
        for сontract in queryset:
            course = CalcCourse().get(contract_merchant=сontract, incoming=100.0)
            break
        self.message_user(request, f"Расчет выполнен {course}", level=messages.SUCCESS)

    @admin.register(MerchantBanks, site=custom_admin_site)
    class MerchantBanksAdmin(admin.ModelAdmin):
        list_display = ["id", "merchant", "name", "code", "code_nspk", "bik", "goatx_bank"]
        list_filter = ["merchant__title"]
        search_fields = [
            "merchant__title",
            "name",
            "code",
            "code_nspk",
            "bik",
            "goatx_bank__code",
            "goatx_bank__name",
        ]
