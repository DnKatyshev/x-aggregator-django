from django.contrib import admin

from TraderApp.models import Trader, TraderContract


@admin.register(Trader)
class TraderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_account', 'balance', 'frozen_balance', 'reward', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['id', 'user_account__username']


@admin.register(TraderContract)
class TraderContractAdmin(admin.ModelAdmin):
    list_display = ['id', 'trader', 'direction', 'min_limit', 'max_limit', 'fee', 'created_at', 'updated_at']
    list_filter = ['trader']
    search_fields = ['id', 'trader__user_account__username', 'direction__give_away__name', 'direction__receive__name']
