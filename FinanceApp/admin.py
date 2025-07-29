import base64
import csv
from datetime import datetime
import io
import logging
from django.contrib import messages

from .signals import send_callback

logger = logging.getLogger(__name__)

import qrcode
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.timezone import localtime

from AppealsApp.models import Appeal
from custom_admin.sites import custom_admin_site
from FinanceApp.models import BalanceOperation, Deposit, Orders, Withdraw, WithdrawOwner
from FinanceApp.utils.order_payment_utils import order_deadlines
from MerchantApp.models import Merchant, MerchantContracts
from TraderApp.models import Trader, TraderContractRange, TraderContract
from UsersApp.models import UserGroup
from utils.calculate import CalcCourse
from UsersApp.models import UserAccounts
from .utils.dashboard_admin_utils import setup_dashboard_context, clear_dashboard_cache
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from django.db.models import Q, QuerySet


class AppealInline(admin.TabularInline):
    model = Appeal
    extra = 1
    fields = ["sum", "user", "status", "reason"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=[UserGroup.Groups.ADMIN, UserGroup.Groups.SUPPORT]).exists():
            return qs
        elif request.user.groups.filter(name__in=[UserGroup.Groups.PLATFORM, UserGroup.Groups.MERCHANT]).exists():
            return qs.filter(user=request.user)
        return qs

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
                kwargs["queryset"] = kwargs.get("queryset", UserAccounts.objects.all()).filter(id=request.user.id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class BalanceOperationInline(admin.TabularInline):
    model = BalanceOperation
    extra = 0
    readonly_fields = ("type", "user", "sum", "amount_before", "amount_after", "created_at")
    can_delete = False
    verbose_name = "Операции по сделке"
    verbose_name_plural = "Операции по сделке"

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name="Мерчант").exists():
            return qs.filter(
                type__in=[BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW, BalanceOperation.Type.BALANCE_FREEZE, BalanceOperation.Type.MERCHANT_DEPOSIT]
            )
        elif request.user.groups.filter(name="Трейдер (Платформа)").exists():
            return qs.filter(
                type__in=[
                    BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW,
                    BalanceOperation.Type.BALANCE_FREEZE,
                    BalanceOperation.Type.FROZEN_BALANCE_REFUND,
                    BalanceOperation.Type.TRADER_REWARD,
                ]
            )
        return qs


@admin.register(Orders, site=custom_admin_site)
class OrdersAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "requisite__currency__bank",
        "way",
        "merchant",
        "trader",
        "incoming_sum",
        "country",
        "status",
        "timestamps",
    )
    list_filter = (
        "status",
        "stock_market",
        "merchant",
        "trader",
        "created_at",
        "way",
        "merchant_agent",
        "trader_agent",
        "country",
        "requisite__currency__bank",
    )

    def get_list_filter(self, request):
        group_names = set(request.user.groups.values_list("name", flat=True))
        if UserGroup.Groups.ADMIN in group_names or UserGroup.Groups.SUPPORT in group_names or request.user.is_superuser:
            return self.list_filter
        elif UserGroup.Groups.MERCHANT in group_names or UserGroup.Groups.PLATFORM in group_names:
            return ("status", "created_at")
        else:
            return ("status", "stock_market", "created_at")

    search_fields = (
        "id",
        "invid",
        "ps_id",
        "merchant__title",
        "trader__title",
        "merchant__user_account__username",
        "trader__user_account__username",
        "requisite__card_number",
        "requisite__phone_number",
        "requisite__fio",
    )
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "merch_percent",
        "trader_percent",
        "merch_agent_percent",
        "trader_agent_percent",
        "owner_percent",
        "rev_rate",
    )
    fieldsets = (
        (
            "Основная информация",
            {
                "fields": (
                    "id",
                    "invid",
                    "ps_id",
                    "direction",
                    "way",
                    "merchant",
                    "trader",
                    "country",
                    "status",
                    "stock_market",
                    "rate",
                    "rev_rate",
                    "requisite",
                )
            },
        ),
        (
            "Финансовая информация",
            {
                "fields": (
                    "incoming_amount",
                    "outgoing_amount",
                    "commission",
                    "merch_percent",
                    "commission_trader",
                    "trader_percent",
                    "commission_merchant_agent",
                    "commission_trader_agent",
                    "merch_agent_percent",
                    "trader_agent_percent",
                    "commission_owner",
                    "owner_percent",
                    "og_amount",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Системные данные",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                    "merchant_deadline",
                    "trader_deadline",
                ),
                "classes": ("collapse",),
            },
        ),
    )
    merchant_fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "invid",
                    "created_at",
                    "updated_at",
                    "status",
                    "way",
                    "requisite",
                    "incoming_amount",
                    "outgoing_amount",
                    "merch_percent",
                    "stock_market",
                    "rate",
                    "rev_rate",
                )
            },
        ),
    )
    merchant_list_display = ("id", "timestamps", "status", "way", "requisite_str", "incoming_sum", "outgoing_merch")

    trader_fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                    "status",
                    "way",
                    "requisite",
                    "incoming_amount",
                    "outgoing_amount",
                    "trader_percent",
                    "commission_trader",
                    "stock_market",
                    "rate",
                    "rev_rate",
                )
            },
        ),
    )
    trader_list_display = ("id", "timestamps", "status", "way", "requisite_str", "incoming_sum", "comm_trader")

    def timestamps(self, obj):
        return format_html(f"{localtime(obj.created_at).strftime('%d.%m.%Y %H:%M')}<br>{localtime(obj.updated_at).strftime('%d.%m.%Y %H:%M')}")

    timestamps.short_description = "Создано / Обновлено"
    timestamps.admin_order_field = "created_at"

    def incoming_sum(self, obj):
        incoming = round(obj.incoming_amount, obj.direction.give_away.asset.accuracy)
        return format_html(
            f"{incoming} {obj.direction.give_away.asset.readable}",
        )

    incoming_sum.short_description = "Входящая сумма"
    incoming_sum.admin_order_field = "incoming_amount"

    def comm_trader(self, obj):
        commision = round(obj.commission_trader, obj.direction.receive.asset.accuracy)
        return format_html(
            f"{commision} {obj.direction.receive.asset.readable}",
        )

    comm_trader.short_description = "Комиссия платежки/провайдера"
    comm_trader.admin_order_field = "commission_trader"

    def outgoing_merch(self, obj):
        outgoing = round(obj.outgoing_amount, obj.direction.receive.asset.accuracy)
        return format_html(
            f"{outgoing} {obj.direction.receive.asset.readable}",
        )

    outgoing_merch.short_description = "Начисление мерчанту"
    outgoing_merch.admin_order_field = "outgoing_amount"

    def requisite_str(self, obj):
        req = getattr(obj, "requisite", None)
        if not req:
            return None
        values = [getattr(req, attr) for attr in ("fio", "card_number", "phone_number") if getattr(req, attr) is not None]
        return format_html("<br>".join(values)) if values else None

    requisite_str.short_description = "Реквизиты"
    requisite_str.admin_order_field = "requisite"

    def get_readonly_fields(self, request, obj=None):
        """
        Если объект уже существует и его статус "завершено" (confirmed), делаем все поля только для чтения.
        """
        base = ["merch_percent", "trader_percent", "merch_agent_percent", "trader_agent_percent", "owner_percent", "rev_rate"]
        if obj and obj.status == Orders.Status.COMPLETED:
            model_fields = [field.name for field in self.model._meta.fields]
            return base + model_fields
        return super().get_readonly_fields(request, obj=obj)

    def has_delete_permission(self, request, obj=None):
        """
        Запрет на удаление заявок со статусом "завершено" (confirmed)
        """
        if obj and obj.status == Orders.Status.COMPLETED:
            return False
        return super().has_delete_permission(request, obj=obj)

    def get_fieldsets(self, request, obj=None):
        """
        Возвращаем поле(я) для отображения в зависимости от принадлежности пользователя к группе.
        """
        if request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            return self.merchant_fieldsets
        elif request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            return self.trader_fieldsets
        return super().get_fieldsets(request, obj)

    def get_list_display(self, request):
        """
        Если пользователь из группы — возвращаем упрощённый набор полей для списка объектов.
        """
        if request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            return self.merchant_list_display
        elif request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            return self.trader_list_display
        return super().get_list_display(request)

    def save_model(self, request, obj, form, change):
        """
        При сохраненнии учитываем измененные поля и применяем действия
        """
        old_status = None
        if change:
            old_obj = Orders.objects.only("status").get(pk=obj.pk)
            old_status = old_obj.status
        super().save_model(request, obj, form, change)
        new_status = obj.status
        if {"merchant_deadline", "trader_deadline"}.intersection(form.changed_data):
            order_deadlines(obj)
        if {"incoming_amount"}.intersection(form.changed_data):
            merchant_contract = MerchantContracts.objects.filter(merchant=obj.merchant, direction=obj.direction).first()
            selected_range = (
                TraderContractRange.objects.filter(
                    contract__trader=obj.trader,
                    contract__direction=obj.direction,
                    min_limit__lte=obj.incoming_amount,
                    max_limit__gte=obj.incoming_amount,
                )
                .order_by("fee")
                .first()
            )

            agent_merch_fee_percent = getattr(merchant_contract.agent_contract, "fee", 0)
            trader_contract = TraderContract.objects.filter(trader=obj.trader).select_related("agent_contract").first()
            if trader_contract and trader_contract.agent_contract:
                agent_trader_fee_percent = getattr(trader_contract.agent_contract, "fee", 0)
            else:
                agent_trader_fee_percent = 0
            calc = CalcCourse().get_all_fee(
                obj.direction,
                obj.incoming_amount,
                merchant_contract.stock_market,
                merchant_contract.fee,
                selected_range.fee,
                agent_merch_fee_percent,
                agent_trader_fee_percent,
            )
            obj.outgoing_amount = calc.get("outgoing")
            obj.commission = calc.get("abs_fee")
            obj.commission_trader = calc.get("trader_fee")
            obj.commission_merchant_agent = calc.get("agent_merch_fee")
            obj.commission_trader_agent = calc.get("agent_trader_fee")
            obj.merchant_agent = getattr(merchant_contract.agent_contract, "agent", None)
            obj.trader_agent = trader_contract.agent_contract.agent if trader_contract and trader_contract.agent_contract else None
            obj.commission_owner = calc.get("owner_fee")
            obj.save()
        if "status" in form.changed_data:
            if old_status == Orders.Status.CANCELED and new_status == Orders.Status.COMPLETED:
                with transaction.atomic():
                    obj.pending()
                    obj.completed()
                return
            if new_status == Orders.Status.COMPLETED:
                obj.completed()
            elif new_status == Orders.Status.CANCELED:
                obj.canceled()
            elif new_status == Orders.Status.DISPUTE:
                obj.dispute()

    inlines = [AppealInline, BalanceOperationInline]

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "export-csv/",
                self.admin_site.admin_view(self.export_csv),
                name="orders_export_csv",
            ),
            path(
                "clear-dashboard-cache/",
                self.admin_site.admin_view(self.clear_dashboard_cache),
                name="orders_clear_dashboard_cache",
            ),
        ]
        return custom_urls + urls

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=[UserGroup.Groups.ADMIN, UserGroup.Groups.SUPPORT]).exists():
            return qs
        elif request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            return qs.filter(trader__user_account=request.user)
        elif request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            return qs.filter(merchant__user_account=request.user)
        elif request.user.groups.filter(name=UserGroup.Groups.REFERRAL).exists():
            agent = request.user.agent.last()
            return qs.filter(Q(merchant__agent=agent) | Q(trader__agent=agent)) if agent else qs.none()
        return qs

    export_headers = {}

    def get_export_fields(self, request):
        if request.user.groups.filter(name__in=[UserGroup.Groups.ADMIN, UserGroup.Groups.OWNER]).exists():
            return (
                "id",
                "invid",
                "direction__give_away",
                "way",
                "status",
                "created_at",
                "country",
                "stock_market",
                "rate",
                "incoming_amount",
                "og_amount",
                "merchant",
                "merch_percent",
                "outgoing_amount",
                "commission",
                "trader",
                "trader_percent",
                "commission_trader",
                "merch_agent_percent",
                "trader_agent_percent",
                "commission_merchant_agent",
                "commission_trader_agent",
                "owner_percent",
                "commission_owner",
                "requisite__card_number",
                "requisite__fio",
                "requisite__phone_number",
            )
        elif request.user.groups.filter(name__in=[UserGroup.Groups.MERCHANT]).exists():
            return (
                "id",
                "invid",
                "direction__give_away",
                "way",
                "status",
                "created_at",
                "country",
                "stock_market",
                "rate",
                "incoming_amount",
                "og_amount",
                "merchant",
                "merch_percent",
                "outgoing_amount",
                "commission",
                "requisite__card_number",
                "requisite__fio",
                "requisite__phone_number",
            )
        elif request.user.groups.filter(name__in=[UserGroup.Groups.PLATFORM]).exists():
            return (
                "id",
                "direction__give_away",
                "way",
                "status",
                "created_at",
                "country",
                "stock_market",
                "rate",
                "incoming_amount",
                "og_amount",
                "trader",
                "trader_percent",
                "commission_trader",
                "requisite__card_number",
                "requisite__fio",
                "requisite__phone_number",
            )
        elif request.user.groups.filter(name__in=[UserGroup.Groups.REFERRAL]).exists():
            return (
                "id",
                "invid",
                "direction__give_away",
                "way",
                "status",
                "created_at",
                "country",
                "stock_market",
                "rate",
                "incoming_amount",
                "og_amount",
                "merch_agent_percent",
                "trader_agent_percent",
                "commission_merchant_agent",
                "commission_trader_agent",
            )
        else:
            return (
                "id",
                "invid",
                "direction__give_away",
                "way",
                "status",
                "created_at",
                "country",
                "stock_market",
                "rate",
                "incoming_amount",
                "og_amount",
            )

    def _percent(self, commission, obj):
        try:
            base = obj.incoming_amount
            value = commission / obj.rate if obj.rate else 0
            pct = (1 - (base - value) / base) * 100
        except (TypeError, ZeroDivisionError):
            return None
        return round(pct, 4)

    @admin.display(description="% комиссии мерчанта", ordering=None)
    def merch_percent(self, obj):
        return self._percent(obj.commission, obj) or "—"

    @admin.display(description="% комиссии платежки/провайдера")
    def trader_percent(self, obj):
        return self._percent(obj.commission_trader, obj) or "—"

    @admin.display(description="% комиссии агента мерчанта")
    def merch_agent_percent(self, obj):
        return self._percent(obj.commission_merchant_agent, obj) or "—"

    @admin.display(description="% комиссии агента платежки/провайдера")
    def trader_agent_percent(self, obj):
        return self._percent(obj.commission_trader_agent, obj) or "—"

    @admin.display(description="% комиссии владельца")
    def owner_percent(self, obj):
        return self._percent(obj.commission_owner, obj) or "—"

    @admin.display(description="Курс перевернутый")
    def rev_rate(self, obj):
        try:
            rate = obj.rate if obj.rate > 1 else 1 / obj.rate
        except (TypeError, ZeroDivisionError):
            return "—"
        return round(rate, 4)

    def export_csv(self, request):
        """
        Генерируем CSV по тем же фильтрам/поиску, что и ChangeList.
        Используем стандартную фильтрацию Django admin.
        """
        from django.http import QueryDict
        import csv

        try:
            # Создаем отфильтрованные параметры для changelist (без пользовательских)
            filtered_params = QueryDict(mutable=True)
            date_from = request.GET.get("date_from", "")
            date_to = request.GET.get("date_to", "")

            for key, value in request.GET.items():
                if key not in ["date_from", "date_to"]:
                    filtered_params[key] = value

            # Создаем временный request для changelist
            class FilteredRequest:
                def __init__(self, original_request, filtered_get):
                    for attr in dir(original_request):
                        if not attr.startswith("_") and attr != "GET":
                            try:
                                setattr(self, attr, getattr(original_request, attr))
                            except (AttributeError, TypeError):
                                pass
                    self.GET = filtered_get
                    self.META = original_request.META
                    self.user = original_request.user
                    self.session = original_request.session

            filtered_request = FilteredRequest(request, filtered_params)

            # Получаем queryset через changelist
            cl = self.get_changelist_instance(filtered_request)
            qs = cl.get_queryset(filtered_request)

            # Применяем пользовательские фильтры по дате
            if date_from and date_from.strip():
                try:
                    date_from_obj = datetime.datetime.strptime(date_from.strip(), "%Y-%m-%d").date()
                    qs = qs.filter(created_at__date__gte=date_from_obj)

                except ValueError:
                    logger.warning(f"Неверный формат date_from: {date_from}")

            if date_to and date_to.strip():
                try:
                    date_to_obj = datetime.datetime.strptime(date_to.strip(), "%Y-%m-%d").date()
                    qs = qs.filter(created_at__date__lte=date_to_obj)
                except ValueError:
                    logger.warning(f"Неверный формат date_to: {date_to}")

            # Получаем отфильтрованные данные через changelist
            cl = self.get_changelist_instance(request)
            qs = cl.get_queryset(request)

            # Проверяем количество записей
            if qs.count() > 10000:
                messages.warning(request, "Слишком много записей для экспорта. Используйте фильтры для уменьшения выборки.")
                return self.changelist_view(request)

            # Создаем CSV ответ
            now = timezone.localtime().strftime("%Y%m%d_%H%M%S")
            filename = f"orders_{now}.csv"
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            response.write("\ufeff".encode("utf8"))  # BOM для Excel

            # Записываем данные
            writer = csv.writer(response)
            fields = self.get_export_fields(request)
            writer.writerow([self._get_export_header(n) for n in fields])

            def sanitize(val):
                if val is None:
                    return ""
                s = str(val)
                return ("'" + s) if s and s[0] in ("=", "+", "-", "@") else s

            for obj in qs.iterator():
                try:
                    writer.writerow([sanitize(self._get_export_value(obj, n)) for n in fields])
                except Exception as e:
                    logger.error(f"Ошибка экспорта заявки {obj.id}: {e}")
                    continue

            logger.info(f"Экспортировано {qs.count()} заявок пользователем {request.user.username}")
            return response

        except Exception as e:
            logger.error(f"Ошибка CSV экспорта: {e}", exc_info=True)
            messages.error(request, f"Ошибка при экспорте данных: {str(e)}")
            return self.changelist_view(request)

    def changelist_view(self, request, extra_context=None):
        """
        Переопределяем changelist_view для добавления дашборда
        """
        if extra_context is None:
            extra_context = {}

        # Всегда настраиваем export URL в начале
        export_url = reverse("admin:orders_export_csv", current_app=self.admin_site.name)
        query = request.GET.urlencode()
        extra_context["export_url"] = f"{export_url}?{query}" if query else export_url

        # Сохраняем параметры даты
        date_from = request.GET.get("date_from", "")
        date_to = request.GET.get("date_to", "")

        # Если есть параметры даты, обрабатываем их отдельно
        if date_from or date_to:
            # Создаем копию GET без наших параметров
            filtered_params = request.GET.copy()
            filtered_params.pop("date_from", None)
            filtered_params.pop("date_to", None)

            # Временно подменяем GET параметры
            original_get = request.GET
            request.GET = filtered_params

            try:
                # ВАЖНО: Добавляем дашборд контекст ПЕРЕД вызовом parent метода
                extra_context = setup_dashboard_context(request, self, extra_context)

                # Вызываем родительский метод
                response = super().changelist_view(request, extra_context)

                # Если это редирект, добавляем параметры даты обратно
                if hasattr(response, "status_code") and response.status_code == 302:
                    location = response.get("Location", "")
                    if location:
                        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

                        parsed = urlparse(location)
                        query_params = parse_qs(parsed.query)

                        # Добавляем параметры даты
                        if date_from:
                            query_params["date_from"] = [date_from]
                        if date_to:
                            query_params["date_to"] = [date_to]

                        # Формируем новый URL
                        new_query = urlencode(query_params, doseq=True)
                        new_location = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))
                        response["Location"] = new_location

                return response

            finally:
                # Восстанавливаем исходные GET параметры
                request.GET = original_get

        # Стандартная обработка без параметров даты
        # Настраиваем export URL
        export_url = reverse("admin:orders_export_csv", current_app=self.admin_site.name)
        query = request.GET.urlencode()
        extra_context["export_url"] = f"{export_url}?{query}" if query else export_url
        extra_context = setup_dashboard_context(request, self, extra_context)

        return super().changelist_view(request, extra_context=extra_context)

    def _get_export_value(self, obj, name):
        if hasattr(self, name) and callable(getattr(self, name)):
            return getattr(self, name)(obj)
        if "__" in name:
            val = obj
            for part in name.split("__"):
                val = getattr(val, part, None)
                if val is None:
                    return None
            return val
        return getattr(obj, name, None)

    def _get_export_header(self, name):
        if name in self.export_headers:
            return self.export_headers[name]
        if hasattr(self, name) and callable(getattr(self, name)):
            return getattr(self, name).short_description or name
        if "__" in name:
            model = self.model
            parts = name.split("__")
            for part in parts[:-1]:
                model = model._meta.get_field(part).related_model
            field = model._meta.get_field(parts[-1])
        else:
            field = self.model._meta.get_field(name)
        return field.verbose_name

    #  метод для принудительной очистки кэша
    def clear_dashboard_cache(self, request):
        """Очистка кэша дашборда"""
        clear_dashboard_cache()
        messages.success(request, "Кэш дашборда очищен")
        return self.changelist_view(request)

    actions = ["callback"]

    @admin.action(description="Переотправить колбэк")
    def callback(self, request, queryset: QuerySet[Orders]):
        for order in queryset:
            send_callback(order)
        self.message_user(request, f"Отправлен {len(queryset)} колбэк", level=messages.SUCCESS)


@admin.register(Deposit, site=custom_admin_site)
class DepositAdmin(admin.ModelAdmin):
    list_display = ("id", "trader", "amount", "deposit_type", "status", "created_at")
    list_filter = ("deposit_type", "status", "created_at")
    search_fields = ("trader__user_account__username", "id")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "qr_code_display")  # "wallet_address"
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "trader",
                    "amount",
                    "deposit_type",
                    "status",
                    "wallet_address",
                    "qr_code_display",
                )
            },
        ),
        (
            "Технические данные",
            {"fields": ("id", "created_at"), "classes": ("collapse",)},
        ),
    )

    def get_changeform_initial_data(self, request):
        """
        Если пользователь состоит в группе трейдеров, загружаем поле trader значением,
        связанным с текущим пользователем.
        """
        initial = super().get_changeform_initial_data(request)
        if request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            try:
                trader_instance = Trader.objects.get(user_account=request.user)
                initial["trader"] = trader_instance.pk
            except Trader.DoesNotExist:
                pass
        return initial

    def get_form(self, request, obj=None, **kwargs):
        """
        Если пользователь из группы трейдеров и объект новый, пытаемся задать начальное значение для поля trader
        и делаем его disabled, если оно присутствует в форме.
        """
        form = super().get_form(request, obj, **kwargs)
        if not obj and request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists():
            try:
                trader_instance = Trader.objects.get(user_account=request.user)
                if "trader" in form.base_fields:
                    form.base_fields["trader"].initial = trader_instance.pk
                    form.base_fields["trader"].disabled = True
                if "status" in form.base_fields:
                    form.base_fields["status"].disabled = True
                if "wallet_address" in form.base_fields:
                    form.base_fields["wallet_address"].initial = "Введите корректный кошелек"
                    form.base_fields["wallet_address"].disabled = True
            except Trader.DoesNotExist:
                pass
        return form

    def qr_code_display(self, obj):
        """
        Генерация и отображение QR-кода для wallet_address.
        Если кошелек отсутствует, возвращается сообщение.
        """
        if not obj.wallet_address:
            return "Кошелек не назначен"

        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(obj.wallet_address)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        img_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        html = f'<img src="data:image/png;base64,{img_base64}" width="200" height="200" />'
        return mark_safe(html)

    qr_code_display.short_description = "QR код кошелька"

    def save_model(self, request, obj, form, change):
        """
        При сохраненнии учитываем измененные поля и применяем действия
        """
        if change:
            if form.cleaned_data["status"] == True:
                obj.receive()
        super().save_model(request, obj, form, change)


@admin.register(Withdraw, site=custom_admin_site)
class WithdrawAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "merchant",
        "amount",
        "wallet_address",
        "status",
        "created_at",
        "updated_at",
    )
    list_filter = ("created_at", "status")
    search_fields = ("merchant__user_account__username", "id", "wallet_address")
    readonly_fields = ("created_at", "updated_at")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            return qs.filter(merchant__user_account=request.user)
        return qs

    def get_form(self, request, obj=None, **kwargs):
        """
        Для пользователя из группы мерчант заполняем поля и деактивируем те что не положено редактировать.
        """
        form = super().get_form(request, obj, **kwargs)
        if not obj and request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists():
            try:
                merchant = Merchant.objects.get(user_account=request.user)
                if "merchant" in form.base_fields:
                    form.base_fields["merchant"].initial = merchant.pk
                    form.base_fields["merchant"].disabled = True
                if "status" in form.base_fields:
                    form.base_fields["status"].disabled = True
                if "amount" in form.base_fields:
                    form.base_fields["amount"].initial = merchant.balance
            except Trader.DoesNotExist:
                pass
        return form

    def save_model(self, request, obj, form, change):
        """
        При сохраненнии учитываем измененные поля и применяем действия
        """
        if not change:
            try:
                obj.freeze(obj.amount)
            except ValidationError as e:
                form.add_error("amount", e)
                raise
        elif {"status"}.intersection(form.changed_data) and obj.status == True:
            obj.approve(obj.amount)
        super().save_model(request, obj, form, change)


@admin.register(WithdrawOwner, site=custom_admin_site)
class WithdrawOwnerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "amount",
        "wallet_address",
        "status",
        "created_at",
        "updated_at",
    )
    list_filter = ("created_at", "status")
    search_fields = ("id", "wallet_address")
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        """
        При сохраненнии учитываем измененные поля и применяем действия
        """
        if not change and obj.status == True:
            obj.freeze(obj.amount)
            obj.approve(obj.amount)
        elif not change:
            obj.freeze(obj.amount)
        elif {"status"}.intersection(form.changed_data) and obj.status == True:
            obj.approve(obj.amount)
        super().save_model(request, obj, form, change)
