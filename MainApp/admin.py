from django.contrib import admin
from django.utils.safestring import mark_safe

from .models import *


@admin.register(Assets)
class AssetsAdmin(admin.ModelAdmin):
    list_display = ('name', 'logo_preview', 'code', 'readable', 'group', 'accuracy')
    search_fields = ('name', 'code')
    list_filter = ('group',)
    readonly_fields = ('logo_preview',)

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = 'Превью логотипа'
    fieldsets = (
        (None, {
            'fields': ('name', 'code', 'group')
        }),
        ('Дополнительно', {
            'fields': ('readable', 'accuracy'),
            'classes': ('collapse',)
        }),
        ('Изображение', {
            'fields': ('logo', 'logo_preview')
        }),
    )


@admin.register(Countries)
class CountriesAdmin(admin.ModelAdmin):
    list_display = ('name', 'flag_preview', 'code', 'tel_code', 'default_asset')
    search_fields = ('name', 'code')
    list_filter = ('default_asset',)
    raw_id_fields = ('default_asset',)
    readonly_fields = ('flag_preview',)

    def flag_preview(self, obj):
        if obj.flag:
            return mark_safe(f'<img src="{obj.flag.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    flag_preview.short_description = 'Превью флага'
    fieldsets = (
        ('Основное', {
            'fields': ('name', 'code', 'tel_code', 'default_asset')
        }),
        ('Изображения', {
            'fields': ('flag', 'flag_preview')
        }),
    )


@admin.register(Banks)
class BanksAdmin(admin.ModelAdmin):
    list_display = ('name', 'logo_preview', 'code', 'code_nspk')
    search_fields = ('name', 'code')
    readonly_fields = ('logo_preview',)

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = 'Превью логотипа'
    fieldsets = (
        ('Основное', {
            'fields': ('name', 'code', 'code_nspk')
        }),
        ('Логотип', {
            'fields': ('logo', 'logo_preview')
        }),
    )


@admin.register(Currencies)
class CurrenciesAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'asset', 'bank')
    search_fields = ('name', 'code')
    list_filter = ('asset', 'bank')
    raw_id_fields = ('asset', 'bank')


@admin.register(Directions)
class DirectionsAdmin(admin.ModelAdmin):
    list_display = ('give_away', 'receive')
    search_fields = ('give_away__name', 'receive__name')
    list_filter = ('give_away', 'receive')
    raw_id_fields = ('give_away', 'receive')


@admin.register(Symbols)
class SymbolsAdmin(admin.ModelAdmin):
    list_display = ('code', 'left', 'right')
    search_fields = ('code',)
    raw_id_fields = ('left', 'right')


@admin.register(StockMarkets)
class StockMarketsAdmin(admin.ModelAdmin):
    list_display = ('name', 'logo_preview', 'symbols_count')
    filter_horizontal = ('symbols',)
    readonly_fields = ('logo_preview',)

    def symbols_count(self, obj):
        return obj.symbols.count()

    symbols_count.short_description = 'Количество символов'

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 200px;" />')
        return "Нет изображения"

    logo_preview.short_description = 'Превью логотипа'