from django.contrib import admin, messages

from MerchantApp.models import Merchant, MerchantContracts
from utils.calculate import calc_course_for_order


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_account', 'title', 'balance', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['id', 'user_account__username', 'title']


@admin.register(MerchantContracts)
class MerchantContractsAdmin(admin.ModelAdmin):
    list_display = ['id', 'merchant', 'stock_market', 'direction', 'min_amount', 'max_amount', 'sla', 'lifetime_order',
                    'created_at', 'updated_at']
    list_filter = ['merchant']
    search_fields = ['id', 'merchant__title', 'stock_market__name', 'direction__give_away__name',
                     'direction__receive__name', 'min_amount', 'max_amount']

    actions = ['calculate_action']

    @admin.action(description="Выполнить расчет (тестовая)")
    def calculate_action(self, request, queryset):
        for сontract in queryset:
            course = calc_course_for_order(contract_merchant=сontract, incoming=100.0)
            break
        self.message_user(request, f"Расчет выполнен {course}", level=messages.SUCCESS)
