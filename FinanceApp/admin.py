import base64
import io

import qrcode
from django.contrib import admin
from django.utils.safestring import mark_safe

from FinanceApp.models import Orders, Deposit
from TraderApp.models import Trader


# @admin.register(Orders)
# class OrdersAdmin(admin.ModelAdmin):
#     list_display = ['id', 'direction', 'merchant', 'trader', 'incoming_amount', 'outgoing_amount', 'county', 'status', 'rate', 'stock_market', 'created_at', 'updated_at']
#     list_filter = ['status', 'merchant', 'direction']
#     search_fields = ['order_id', 'amount', 'county', 'currency', 'source_rate', 'status', 'type', 'rate']

@admin.register(Orders)
class OrdersAdmin(admin.ModelAdmin):
    list_display = (
        "id", "direction", "merchant", "trader", "incoming_amount", "outgoing_amount",
        "county", "status", "rate", "stock_market", "created_at", "updated_at"
    )
    list_filter = ("status", "stock_market", "merchant", "trader", "created_at")
    search_fields = ("id", "merchant__user_account__username", "trader__user_account__username")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        ("Основная информация", {
            "fields": ("direction", "merchant", "trader", "county", "status", "stock_market", "rate")
        }),
        ("Финансовая информация", {
            "fields": (
                "incoming_amount", "outgoing_amount", "commission", "commission_trader",
                "commission_merchant", "commission_agent"
            ),
            "classes": ("collapse",)
        }),
        ("Системные данные", {
            "fields": ("id", "created_at", "updated_at"),
            "classes": ("collapse",)
        })
    )


@admin.register(Deposit)
class DepositAdmin(admin.ModelAdmin):
    list_display = ("id", "trader", "amount", "deposit_type", "status", "created_at")
    list_filter = ("deposit_type", "status", "created_at")
    search_fields = ("trader__user_account__username", "id")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "target_wallet", "qr_code_display")
    fieldsets = (
        (None, {
            "fields": ("trader", "amount", "deposit_type", "status", "target_wallet")
        }),
        ("Технические данные", {
            "fields": ("id", "created_at"),
            "classes": ("collapse",)
        })
    )

    def get_changeform_initial_data(self, request):
        """
        Если пользователь состоит в группе трейдеров, предварительно загружаем поле trader.
        """
        initial = super().get_changeform_initial_data(request)
        if request.user.groups.filter(name='traders').exists():
            try:
                trader_instance = Trader.objects.get(user=request.user)
                initial['trader'] = trader_instance.pk
            except Trader.DoesNotExist:
                pass
        return initial

    def get_readonly_fields(self, request, obj=None):
        """
        Если пользователь состоит в группе трейдеров, поле trader становится доступным только для чтения.
        """
        ro_fields = list(self.readonly_fields)
        if request.user.groups.filter(name='traders').exists():
            ro_fields.append('trader')
        return ro_fields

    def qr_code_display(self, obj):
        """
        Генерация и отображение QR-кода для target_wallet.
        Если кошелек отсутствует, возвращается сообщение.
        """
        if not obj.target_wallet:
            return "Кошелек не назначен"

        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(obj.target_wallet)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        img_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        html = f'<img src="data:image/png;base64,{img_base64}" width="200" height="200" />'
        return mark_safe(html)

    qr_code_display.short_description = "QR код кошелька"