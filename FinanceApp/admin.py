from django.contrib import admin
from FinanceApp.models import Orders
from AppealsApp.models import Appeal

class AppealInline(admin.TabularInline):
    model = Appeal
    extra = 1
    fields = ['invoice', 'sum', 'user', 'status']
    readonly_fields = ['invoice']

@admin.register(Orders)
class OrdersAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'direction', 'merchant', 'trader', 'incoming_amount',
        'outgoing_amount', 'county', 'status', 'rate',
        'stock_market', 'created_at', 'updated_at'
    ]
    list_filter = ['status', 'merchant', 'direction']
    search_fields = ['id', 'incoming_amount', 'outgoing_amount', 'county__name', 'status', 'rate']
    inlines = [AppealInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_staff or request.user.groups.filter(name__in=['Администратор', 'Support']).exists():
            return qs
        elif request.user.groups.filter(name="Трейдер (Платформа)").exists():
            return qs.filter(trader=request.user)
        elif request.user.groups.filter(name="Мерчант").exists():
            return qs.filter(merchant=request.user)
        return qs
