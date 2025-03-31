from django.contrib import admin

from FinanceApp.models import Orders


@admin.register(Orders)
class OrdersAdmin(admin.ModelAdmin):
    list_display = ['id', 'direction', 'merchant', 'trader', 'incoming_amount', 'outgoing_amount', 'county', 'status', 'rate', 'stock_market', 'created_at', 'updated_at']
    list_filter = ['status', 'merchant', 'direction']
    search_fields = ['order_id', 'amount', 'county', 'currency', 'source_rate', 'status', 'type', 'rate']
