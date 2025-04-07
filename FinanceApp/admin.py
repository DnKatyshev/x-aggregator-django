import base64
import io

import qrcode
from django import forms
from django.contrib import admin
from django.utils.safestring import mark_safe

from FinanceApp.models import Orders, Deposit
from TraderApp.models import Trader
from FinanceApp.models import Orders
from AppealsApp.models import Appeal

class AppealInline(admin.TabularInline):
    model = Appeal
    extra = 1
    fields = ['invoice', 'sum', 'user', 'status']
    readonly_fields = ['invoice']

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=['Администратор', 'Support']).exists():
            return qs
        elif request.user.groups.filter(name="Трейдер (Платформа)").exists() or request.user.groups.filter(name="Мерчант").exists():
            return qs.filter(user=request.user)
        return qs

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
    inlines = [AppealInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=['Администратор', 'Support']).exists():
            return qs
        elif request.user.groups.filter(name="Трейдер (Платформа)").exists():
            return qs.filter(trader__user_account=request.user)
        elif request.user.groups.filter(name="Мерчант").exists():
            return qs.filter(merchant__user_account=request.user)
        return qs


@admin.register(Deposit)
class DepositAdmin(admin.ModelAdmin):
    list_display = ("id", "trader", "amount", "deposit_type", "status", "created_at")
    list_filter = ("deposit_type", "status", "created_at")
    search_fields = ("trader__user_account__username", "id")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "qr_code_display")   # "target_wallet"
    fieldsets = (
        (None, {
            "fields": ("trader", "amount", "deposit_type", "status", "target_wallet", "qr_code_display")
        }),
        ("Технические данные", {
            "fields": ("id", "created_at"),
            "classes": ("collapse",)
        })
    )

    def get_changeform_initial_data(self, request):
        """
        Если пользователь состоит в группе трейдеров, загружаем поле trader значением,
        связанным с текущим пользователем.
        """
        initial = super().get_changeform_initial_data(request)
        if request.user.groups.filter(name='Трейдер (Платформа)').exists():
            try:
                trader_instance = Trader.objects.get(user_account=request.user)
                initial['trader'] = trader_instance.pk
            except Trader.DoesNotExist:
                pass
        return initial

    def get_form(self, request, obj=None, **kwargs):
        """
        Если пользователь из группы трейдеров и объект новый, пытаемся задать начальное значение для поля trader
        и делаем его disabled, если оно присутствует в форме.
        """
        form = super().get_form(request, obj, **kwargs)
        if not obj and request.user.groups.filter(name='Трейдер (Платформа)').exists():
            try:
                trader_instance = Trader.objects.get(user_account=request.user)
                if 'trader' in form.base_fields:
                    form.base_fields['trader'].initial = trader_instance.pk
                    form.base_fields['trader'].disabled = True
                if 'status' in form.base_fields:
                    form.base_fields['status'].disabled = True
                if 'target_wallet' in form.base_fields:
                    form.base_fields['target_wallet'].initial = 'hjfKSDF2326F7JDfl23DLSAFsfds342few'
                    form.base_fields['target_wallet'].disabled = True
            except Trader.DoesNotExist:
                pass
        return form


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
