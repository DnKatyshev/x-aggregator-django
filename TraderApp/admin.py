from typing import Any
from django.contrib import admin
from django.db.models.query import QuerySet
from django.http import HttpRequest
from django.utils import timezone

from custom_admin.sites import custom_admin_site
from TraderApp.models import Trader, TraderBanks, TraderContract, TraderContractRange, TraderDetails
from UsersApp.models import UserAccounts, UserGroup


@admin.register(Trader, site=custom_admin_site)
class TraderAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "title",
        "user_account",
        "formatted_balance",
        "formatted_frozen_balance",
        "stopped",
        "is_active",
        "created_at",
        "updated_at",
    ]
    list_filter = ["is_active"]
    search_fields = ["id", "user_account__username", "title"]
    readonly_fields = ("id", "created_at", "updated_at")

    fieldsets = (
        ("Основная информация", {"fields": ("title", "user_account", "is_active", "agent")}),
        (
            "Баланс платежки",
            {
                "fields": (("balance", "frozen_balance", "state_balance", "balance_limit"),),
                "classes": ("collapse",),
            },
        ),
        (
            "Callbacks",
            {"fields": ("api_platform", "address_sent", "address_received", "callback_appeal"), "classes": ("collapse",)},
        ),
        ("Временные метки", {"fields": ("created_at", "updated_at")}),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            try:
                ua = request.user
            except UserAccounts.DoesNotExist:
                return qs.none()
            return qs.filter(user_account=ua)
        if request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            agent = request.user.agent.last()
            return qs.filter(agent=agent) if agent else qs.none()

        return qs

    def formatted_balance(self, obj):
        return f"{obj.balance:,.2f} USDT"

    formatted_balance.short_description = "Баланс"
    formatted_balance.admin_order_field = "balance"

    def formatted_frozen_balance(self, obj):
        return f"{obj.frozen_balance:,.2f} USDT"

    formatted_frozen_balance.short_description = "Замороженный баланс"
    formatted_frozen_balance.admin_order_field = "frozen_balance"


class TraderContractRangeInline(admin.TabularInline):
    model = TraderContractRange
    extra = 1  # Количество пустых форм для добавления новых диапазонов


@admin.register(TraderContract, site=custom_admin_site)
class TraderContractAdmin(admin.ModelAdmin):
    list_display = ["id", "trader", "direction", "created_at", "updated_at"]
    list_filter = ["created_at"]
    search_fields = [
        "id",
        "trader__user_account__username",
        "trader__title",
        "direction__give_away__name",
        "direction__receive__name",
    ]
    inlines = [TraderContractRangeInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            agent = request.user.agent.last()
            return qs.filter(agent_contract__agent=agent) if agent else qs.none()
        return qs


@admin.register(TraderDetails, site=custom_admin_site)
class TraderDetailsAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "trader",
        "currency",
        "card_number",
        "fio",
        "phone_number",
        "is_details_active",
        "created_at",
        "updated_at",
    ]
    list_filter = ["is_details_active"]
    search_fields = [
        "id",
        "trader__user_account__username",
        "trader__title",
        "currency__name",
        "card_number",
        "fio",
        "phone_number",
    ]

    def get_form(self, request, obj=None, **kwargs):
        """
        При создании нового объекта или если реквизиты активны,
        убираем поле 'blocked_at' из формы.
        При редактировании неактивного объекта поле отображается (но в режиме read-only).
        """
        form = super().get_form(request, obj, **kwargs)
        if obj is None or obj.is_details_active:
            if "blocked_at" in form.base_fields:
                del form.base_fields["blocked_at"]
        return form

    def get_readonly_fields(self, request, obj=None):
        """
        Если объект существует и реквизиты неактивны, делаем blocked_at read-only.
        Таким образом, администратор сможет его увидеть, но не изменить вручную.
        """
        if obj and not obj.is_details_active:
            return self.readonly_fields + ("blocked_at",)
        return self.readonly_fields

    def save_model(self, request, obj, form, change):
        """
        При сохранении, если реквизиты становятся неактивными (is_details_active=False)
        и blocked_at ещё не заполнено, устанавливаем текущее время.
        """
        if not obj.is_details_active and not obj.blocked_at:
            obj.blocked_at = timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(TraderBanks, site=custom_admin_site)
class TraderBanksAdmin(admin.ModelAdmin):
    list_display = ["id", "trader", "name", "code", "code_nspk", "bik", "goatx_bank"]
    list_filter = ["trader__title"]
    search_fields = [
        "trader__title",
        "name",
        "code",
        "code_nspk",
        "bik",
        "goatx_bank__code",
        "goatx_bank__name",
    ]
