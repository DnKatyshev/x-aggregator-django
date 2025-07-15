from django.contrib import admin, messages
from django.utils.safestring import mark_safe

from custom_admin.sites import custom_admin_site
from utils.calculate import CalcCourse

from .models import *


@admin.register(Assets, site=custom_admin_site)
class AssetsAdmin(admin.ModelAdmin):
    list_display = ("name", "logo_preview", "code", "readable", "group", "accuracy")
    search_fields = ("name", "code")
    list_filter = ("group",)
    readonly_fields = ("logo_preview",)

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = "Превью логотипа"
    fieldsets = (
        (None, {"fields": ("name", "code", "group")}),
        (
            "Дополнительно",
            {"fields": ("readable", "accuracy"), "classes": ("collapse",)},
        ),
        ("Изображение", {"fields": ("logo", "logo_preview")}),
    )


@admin.register(Countries, site=custom_admin_site)
class CountriesAdmin(admin.ModelAdmin):
    list_display = ("name", "flag_preview", "code", "tel_code", "default_asset")
    search_fields = ("name", "code")
    list_filter = ("default_asset",)
    raw_id_fields = ("default_asset",)
    readonly_fields = ("flag_preview",)

    def flag_preview(self, obj):
        if obj.flag:
            return mark_safe(f'<img src="{obj.flag.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    flag_preview.short_description = "Превью флага"
    fieldsets = (
        ("Основное", {"fields": ("name", "code", "tel_code", "default_asset")}),
        ("Изображения", {"fields": ("flag", "flag_preview")}),
    )


@admin.register(Banks, site=custom_admin_site)
class BanksAdmin(admin.ModelAdmin):
    list_display = ("name", "logo_preview", "code", "code_nspk", "country__name")
    search_fields = ("name", "code", "country__name")
    list_filter = ("country__name",)
    readonly_fields = ("logo_preview",)

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = "Превью логотипа"
    fieldsets = (
        ("Основное", {"fields": ("name", "code", "code_nspk", "country")}),
        ("Логотип", {"fields": ("logo", "logo_preview")}),
    )


@admin.register(Currencies, site=custom_admin_site)
class CurrenciesAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "asset", "bank")
    search_fields = ("name", "code")
    list_filter = ("asset", "bank")
    raw_id_fields = ("asset", "bank")


@admin.register(Directions, site=custom_admin_site)
class DirectionsAdmin(admin.ModelAdmin):
    list_display = ("id", "give_away", "receive")
    search_fields = ("give_away__name", "receive__name")
    list_filter = ("give_away", "receive")
    raw_id_fields = ("give_away", "receive")

    actions = ["calculate_action"]

    @admin.action(description="Выполнить расчет (Тестовое)")
    def calculate_action(self, request, queryset):
        for direction in queryset:
            course = CalcCourse().direction(direction, fee=5, incoming=100)
            break
        self.message_user(request, f"Расчет выполнен {course}", level=messages.SUCCESS)


@admin.register(Symbols, site=custom_admin_site)
class SymbolsAdmin(admin.ModelAdmin):
    list_display = ("code", "left", "right")
    search_fields = ("code",)
    raw_id_fields = ("left", "right")


@admin.register(StockMarkets, site=custom_admin_site)
class StockMarketsAdmin(admin.ModelAdmin):
    list_display = ("name", "logo_preview", "symbols_count")
    filter_horizontal = ("symbols",)
    readonly_fields = ("logo_preview",)

    def symbols_count(self, obj):
        return obj.symbols.count()

    symbols_count.short_description = "Количество символов"

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = "Превью логотипа"


@admin.register(Way, site=custom_admin_site)
class WayAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    search_fields = ("name", "code")
