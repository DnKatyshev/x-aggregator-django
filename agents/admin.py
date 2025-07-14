from django.contrib import admin
from .models import Agent, AgentContract, WithdrawAgent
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


@admin.register(WithdrawAgent, site=custom_admin_site)
class WithdrawAgentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "agent",
        "amount",
        "wallet_address",
        "status",
        "created_at",
        "updated_at",
    )
    list_filter = ("created_at", "status")
    search_fields = ("agent__user_account__username", "id", "wallet_address")
    readonly_fields = ("created_at", "updated_at")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            return qs.filter(agent__user_account=request.user)
        return qs

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        is_agent = request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists()

        if not obj and is_agent:
            try:
                agent = Agent.objects.get(user_account=request.user)
                if "agent" in form.base_fields:
                    form.base_fields["agent"].initial = agent.pk
                    form.base_fields["agent"].disabled = True
                if "status" in form.base_fields:
                    form.base_fields["status"].disabled = True
                if "amount" in form.base_fields:
                    form.base_fields["amount"].initial = agent.balance
            except Agent.DoesNotExist:
                pass
        return form

    def save_model(self, request, obj, form, change):
        """
        При сохраненнии учитываем измененные поля и применяем действия
        """
        if not change:
            try:
                obj.freeze(obj.amount)
            except ValidationError as e:
                form.add_error("amount", e)
                raise
        elif {"status"}.intersection(form.changed_data) and obj.status:
            obj.approve(obj.amount)
        super().save_model(request, obj, form, change)
