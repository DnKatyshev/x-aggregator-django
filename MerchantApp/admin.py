from django.contrib import admin

from MerchantApp.models import Merchant, MerchantContracts


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_account', 'title', 'balance', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['id', 'user_account__login', 'title']


@admin.register(MerchantContracts)
class MerchantContractsAdmin(admin.ModelAdmin):
    list_display = ['id', 'merchant', 'stock_market', 'direction', 'min_amount', 'max_amount', 'sla', 'lifetime_order',
                    'created_at', 'updated_at']
    list_filter = ['merchant']
    search_fields = ['id', 'merchant__title', 'stock_market__name', 'direction__give_away__name',
                     'direction__receive__name', 'min_amount', 'max_amount']
