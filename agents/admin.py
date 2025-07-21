from django.contrib import admin
from .models import Agent, AgentContract
from custom_admin.sites import custom_admin_site
from UsersApp.models import UserGroup
from django.core.exceptions import ValidationError


@admin.register(Agent, site=custom_admin_site)
class AgentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user_account",
        "balance",
        "frozen_balance",
        "is_active",
        "created_at",
        "updated_at",
    )
    list_filter = (
        "is_active",
        "created_at",
        "updated_at",
    )
    search_fields = (
        "title",
        "user_account__username",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)
    list_editable = ("is_active",)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "user_account",
                    "title",
                    "is_active",
                )
            },
        ),
        (
            "Баланс",
            {
                "fields": (
                    "balance",
                    "frozen_balance",
                )
            },
        ),
        (
            "Служебная информация",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


@admin.register(AgentContract, site=custom_admin_site)
class AgentContractAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "agent",
        "fee",
        "created_at",
        "updated_at",
    )
    list_filter = (
        "created_at",
        "updated_at",
    )
    search_fields = ("title", "agent__title", "agent__user_account__username")
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "agent",
                    "fee",
                    "is_default",
                )
            },
        ),
        (
            "Служебная информация",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )
