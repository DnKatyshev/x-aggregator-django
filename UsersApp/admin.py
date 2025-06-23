from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group

from custom_admin.sites import custom_admin_site
from UsersApp.models import UserAccounts, UserGroup, UserTwoFactorAuthData

admin.site.unregister(Group)


@admin.register(UserGroup, site=custom_admin_site)
class GroupAdmin(admin.ModelAdmin):
    pass


@admin.register(UserAccounts, site=custom_admin_site)
class UserAccountsAdmin(BaseUserAdmin):
    model = UserAccounts
    list_display = [
        "username",
        "first_name",
        "last_name",
        "patronymic_name",
        "email",
        "is_active",
        "is_confirmed",
        "is_staff",
    ]
    list_filter = ["is_active", "is_confirmed", "is_staff"]
    search_fields = [
        "id",
        "first_name",
        "last_name",
        "patronymic_name",
        "username",
        "email",
    ]

    # Поля для редактирования пользователя
    fieldsets = (
        (None, {"fields": ("username", "password", "email")}),
        (
            "Персональная информация",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "patronymic_name",
                    "birthday",
                )
            },
        ),
        (
            "Статусы и права",
            {
                "fields": (
                    "api_key",
                    "is_active",
                    "is_confirmed",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
    )

    # Поля для создания пользователя
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "password1",
                    "password2",
                ),
            },
        ),
        (
            "Дополнительная информация",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "patronymic_name",
                    "birthday",
                    "email",
                ),
            },
        ),
        (
            "Статусы",
            {
                "fields": ("is_active", "is_confirmed", "is_staff", "groups"),
            },
        ),
    )

    ordering = ("username",)


@admin.register(UserTwoFactorAuthData, site=custom_admin_site)
class UserTwoFactorAuthDataAdmin(admin.ModelAdmin):
    list_display = ("user", "otp_secret", "session_identifier")
    search_fields = ("user__username", "otp_secret", "session_identifier")
    readonly_fields = ("otp_secret", "session_identifier")
    list_select_related = ("user",)
