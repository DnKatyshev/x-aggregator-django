from django.contrib import admin

from MerchantApp.models import ExchangeRequest


@admin.register(ExchangeRequest)
class ExchangeRequestAdmin(admin.ModelAdmin):
    list_display = ['order_id', 'amount', 'county', 'currency', 'status', 'type', 'rate', 'created_at', 'updated_at']
    list_filter = ['status', 'type']
    search_fields = ['order_id', 'amount', 'county', 'currency', 'source_rate', 'status', 'type', 'rate']
