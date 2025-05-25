from django.contrib import admin

from custom_admin.sites import custom_admin_site

from .models import MessageTemplate, TelegramGroup, TelegramUser


@admin.register(TelegramGroup, site=custom_admin_site)
class TelegramGroupAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists() or request.user.is_superuser:
            return qs
        return qs.none()


@admin.register(TelegramUser, site=custom_admin_site)
class TelegramUserAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists() or request.user.is_superuser:
            return qs
        return qs.none()


@admin.register(MessageTemplate, site=custom_admin_site)
class MessageTemplateAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists() or request.user.is_superuser:
            return qs
        return qs.none()
