import base64
import io

import qrcode
from django.contrib import admin
from django.utils.safestring import mark_safe

from FinanceApp.models import Orders, Deposit
from FinanceApp.utils import order_deadlines
from MerchantApp.models import MerchantContracts
from TraderApp.models import Trader, TraderContract
from utils.calculate import calc_course_for_order


@admin.register(Orders)
class OrdersAdmin(admin.ModelAdmin):
    list_display = ("id", "direction", "merchant", "trader", "incoming_amount", "outgoing_amount", "country", "status",
                    "created_at", "updated_at")
    list_filter = ("status", "stock_market", "merchant", "trader", "created_at")
    search_fields = ("id", "merchant__user_account__username", "trader__user_account__username")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        ("Основная информация", {
            "fields": ("direction", "merchant", "trader", "country", "status", "stock_market", "rate", "requisite")
        }),
        ("Финансовая информация", {
            "fields": (
                "incoming_amount", "outgoing_amount", "commission", "commission_trader", "commission_agent"
            ),
            "classes": ("collapse",)
        }),
        ("Системные данные", {
            "fields": ("id", "created_at", "updated_at", 'merchant_deadline', 'trader_deadline'),
            "classes": ("collapse",)
        })
    )
    merchant_fieldsets = (
        (None, {
            "fields": (
                "created_at", "updated_at",
                "status", "requisite", "incoming_amount", "outgoing_amount"
            )
        }),
    )
    merchant_list_display = (
        "created_at", "updated_at", "status", "requisite", "incoming_amount", "outgoing_amount"
    )

    def get_readonly_fields(self, request, obj=None):
        # Если объект уже существует и его статус "завершено" (confirmed), делаем все поля только для чтения.
        if obj and obj.status == Orders.Status.COMPLETED:
            return [field.name for field in self.model._meta.fields]
        return super().get_readonly_fields(request, obj=obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status == Orders.Status.COMPLETED:
            return False
        return super().has_delete_permission(request, obj=obj)

    def get_fieldsets(self, request, obj=None):
        """
        Возвращаем поле(ы) для отображения в зависимости от принадлежности пользователя к группе Мерчант.
        """
        if request.user.groups.filter(name='Мерчант').exists():
            return self.merchant_fieldsets
        return super().get_fieldsets(request, obj)

    def get_list_display(self, request):
        """
        Если пользователь из группы Мерчант — возвращаем упрощённый набор полей для списка объектов.
        """
        if request.user.groups.filter(name='Мерчант').exists():
            return self.merchant_list_display
        return super().get_list_display(request)

    def get_queryset(self, request):
        """
        Фильтруем queryset так, чтобы пользователь из группы merchant видел только свои сделки.
        Остальные пользователи видят все сделки.
        """
        qs = super().get_queryset(request)
        if request.user.groups.filter(name='Мерчант').exists():
            qs = qs.filter(merchant=request.user.merchant)
        if request.user.groups.filter(name='Трейдер (Платформа)').exists():
            qs = qs.filter(trader=request.user.trader)
        return qs

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if {'merchant_deadline', 'trader_deadline'}.intersection(form.changed_data):
            order_deadlines(obj)
        if {'incoming_amount'}.intersection(form.changed_data):
            # решение временное нужен нормальный единый калькулятор
            contract = MerchantContracts.objects.filter(merchant=obj.merchant, direction=obj.direction).first()
            trader_contract = TraderContract.objects.filter(trader=obj.trader, direction=obj.direction).first()
            fee_course = obj.rate * (1 - contract.fee / 100) if obj.rate > 1 else (1 / obj.rate) / (1 - contract.fee / 100)
            outgoing = obj.incoming_amount * fee_course if obj.rate > 1 else obj.incoming_amount / fee_course
            out_without_fee = obj.incoming_amount * obj.rate if obj.rate > 1 else obj.incoming_amount / (1 / obj.rate)
            abs_fee = out_without_fee - outgoing
            obj.outgoing_amount = outgoing
            obj.commission = abs_fee
            obj.commission_trader = abs_fee * trader_contract.fee * 0.1
            obj.save()
        if {'status'}.intersection(form.changed_data) and obj.status == Orders.Status.COMPLETED:
            obj.completed()
        if {'status'}.intersection(form.changed_data) and obj.status == Orders.Status.CANCELED:
            obj.canceled()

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