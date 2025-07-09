import uuid
from collections import OrderedDict

from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.http import HttpRequest
from django.shortcuts import redirect, render
from django.utils import timezone

from AppealsApp.models import Appeal, File
from custom_admin.sites import custom_admin_site
from FinanceApp.models import Orders
from MerchantApp.models import MerchantContracts
from TraderApp.models import TraderContractRange
from utils.calculate import CalcCourse
from django.utils.html import format_html
from UsersApp.models import UserAccounts

from .fitlers import MerchantFilter, TraderFilter


@admin.register(File, site=custom_admin_site)
class FileAdmin(admin.ModelAdmin):
    list_display = ["file", "type", "side", "user", "upload_url"]
    list_filter = ["type", "side", "user"]
    search_fields = ["file", "type", "side", "user__username"]
    autocomplete_fields = ["order"]

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = list(super().get_readonly_fields(request, obj))
        if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
            readonly_fields.extend(["user", "side"])
        return readonly_fields

    def save_model(self, request, obj, form, change):
        if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
            obj.user = request.user
            if request.user.groups.filter(name="Трейдер (Платформа)"):
                obj.side = "trader"
            elif request.user.groups.filter(name="Мерчант"):
                obj.side = "merchant"
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
                kwargs["queryset"] = kwargs.get("queryset", UserAccounts.objects.all()).filter(id=request.user.id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists():
            return qs
        elif request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
            return qs.filter(user=request.user)
        return qs


class UpdateSumForm(forms.Form):
    _selected_action = forms.CharField(widget=forms.MultipleHiddenInput)
    new_sum = forms.IntegerField(label="Новая сумма")


class ExtendExpirationForm(forms.Form):
    _selected_action = forms.CharField(widget=forms.MultipleHiddenInput)
    extra_minutes = forms.IntegerField(label="Дополнительные минуты", initial=30)


@admin.register(Appeal, site=custom_admin_site)
class AppealsAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "order",
        "sum",
        "user",
        "status_with_emoji",
        "files_list",
        "created_datetime",
        "expiration_datetime",
        "is_repeat_payment",
        "status",
    ]
    list_filter = ["status", "user", "status", TraderFilter, MerchantFilter]
    search_fields = [
        "id",
        "order__id",
        "order__invid",
        "sum",
        "user__username",
        "status",
        "expiration_datetime",
    ]
    filter_horizontal = ("files",)  # Add this line for M2M UI
    autocomplete_fields = ["order"]
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "order",
                    "sum",
                    "user",
                    "status",
                    "reason",
                    "files",
                    "files_list",
                    "expiration_datetime",
                    "is_repeat_payment",
                    "service_id",
                )
            },
        ),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists():
            return qs
        elif request.user.groups.filter(name="Трейдер (Платформа)").exists() or request.user.groups.filter(name="Мерчант").exists():
            return qs.filter(user=request.user)
        return qs

    def files_list(self, obj):
        links = []
        for file_obj in obj.files.all():
            url = file_obj.file.url
            name = str(file_obj.file)
            link = format_html('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>', url, name)
            links.append(link)
        return format_html(", ".join(links))

    files_list.short_description = "Ссылки на файлы"

    def has_action_permission(self, request):
        return request.user.groups.filter(name__in=["Администратор", "Support"]).exists()

    def get_readonly_fields(self, request, obj=None):
        print(list(super().get_readonly_fields(request, obj)))
        readonly_fields = ["expiration_datetime", "files_list", "created_datetime", "id"]
        if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
            readonly_fields.append("user")
        return readonly_fields

    def get_actions(self, request):
        actions = super().get_actions(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists():
            if "approve_with_sum" not in actions:
                actions["approve_with_sum"] = (
                    self.approve_with_sum,
                    "approve_with_sum",
                    self.approve_with_sum.short_description,
                )
            if "extend_expiration" not in actions:
                actions["extend_expiration"] = (
                    self.extend_expiration,
                    "extend_expiration",
                    self.extend_expiration.short_description,
                )
            if "reject_appeal" not in actions:
                actions["reject_appeal"] = (
                    self.reject_appeal,
                    "reject_appeal",
                    self.reject_appeal.short_description,
                )
        return actions

    def approve_with_sum(self, obj, request, queryset):
        if not self.has_action_permission(request):
            self.message_user(request, "Недостаточно прав.", level=messages.ERROR)
            return

        count = 0
        for appeal in queryset:
            appeal.status = Appeal.Status.APPROVED
            appeal.save()
            count += 1
            incoming_amount = appeal.sum
            if appeal.is_repeat_payment:
                og_order = appeal.order
                merchant_contract = MerchantContracts.objects.filter(merchant=og_order.merchant, direction=og_order.direction).first()
                selected_range = (
                    TraderContractRange.objects.filter(
                        contract__trader=og_order.trader,
                        contract__direction=og_order.direction,
                        min_limit__lte=incoming_amount,
                        max_limit__gte=incoming_amount,
                    )
                    .order_by("fee")
                    .first()
                )
                outgoing, abs_fee = CalcCourse._basic_calc(
                    og_order.rate,
                    incoming_amount,
                    merchant_contract.fee,
                    og_order.rate > 1,
                )
                calc_data = CalcCourse().get(merchant_contract, incoming_amount)
                order_data = {
                    "direction": og_order.direction,
                    "merchant": og_order.merchant,
                    "trader": og_order.trader,
                    "requisite": og_order.requisite,
                    "incoming_amount": incoming_amount,
                    "outgoing_amount": outgoing,
                    "country": og_order.country,
                    "rate": calc_data["sm_course"],
                    "stock_market": merchant_contract.stock_market,
                    "invid": uuid.uuid4(),
                    "card": og_order.card,
                    "commission": abs_fee,
                    "commission_trader": abs_fee * selected_range.fee * 0.1,
                    "commission_agent": og_order.commission_agent,
                    "merchant_deadline": merchant_contract.sla,
                    "trader_deadline": merchant_contract.lifetime_order,
                }
                new_order = Orders.objects.create(**order_data)
                new_order.completed()
            else:
                order = appeal.order
                order.og_amount = order.incoming_amount
                order.incoming_amount = incoming_amount
                order.save()
                merchant_contract = MerchantContracts.objects.filter(merchant=order.merchant, direction=order.direction).first()
                selected_range = (
                    TraderContractRange.objects.filter(
                        contract__trader=order.trader,
                        contract__direction=order.direction,
                        min_limit__lte=order.incoming_amount,
                        max_limit__gte=order.incoming_amount,
                    )
                    .order_by("fee")
                    .first()
                )
                outgoing, abs_fee = CalcCourse._basic_calc(
                    order.rate,
                    order.incoming_amount,
                    merchant_contract.fee,
                    order.rate > 1,
                )
                order.outgoing_amount = outgoing
                order.commission = abs_fee
                order.commission_trader = abs_fee * selected_range.fee * 0.1
                order.save()
        self.message_user(request, f"Подтверждено {count} апелляций.")
        return redirect(request.get_full_path())

    approve_with_sum.short_description = "✅ Подтвердить с новой суммой"

    def extend_expiration(self, obj, request, queryset):
        if not self.has_action_permission(request):
            self.message_user(request, "Недостаточно прав.", level=messages.ERROR)
            return

        if "apply" in request.POST:
            form = ExtendExpirationForm(request.POST)
            if form.is_valid():
                minutes = form.cleaned_data["extra_minutes"]
                count = 0
                for appeal in queryset:
                    if appeal.expiration_datetime:
                        appeal.expiration_datetime += timezone.timedelta(minutes=minutes)
                        appeal.save()
                        count += 1
                self.message_user(request, f"Продлено {count} апелляций.")
                return redirect(request.get_full_path())
        else:
            form = ExtendExpirationForm(initial={"_selected_action": request.POST.getlist(helpers.ACTION_CHECKBOX_NAME)})

        return render(
            request,
            "admin/extend_expiration.html",
            {
                "appeals": queryset,
                "form": form,
                "title": "Продлить срок действия",
                "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
            },
        )

    extend_expiration.short_description = "⏳ Продлить срок действия"

    def reject_appeal(self, obj, request, queryset):
        if not self.has_action_permission(request):
            self.message_user(request, "Недостаточно прав.", level=messages.ERROR)
            return
        count = queryset.update(status=Appeal.Status.CANCELLED)
        self.message_user(request, f"Отклонено {count} ляций.")

    reject_appeal.short_description = "❌ Отклонить апелляции"

    def save_model(self, request, obj, form, change):
        if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
            obj.user = request.user
        super().save_model(request, obj, form, change)

    def formfield_for_manytomany(self, db_field, request, obj=None, **kwargs):
        if db_field.name == "files":
            if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
                if obj:
                    kwargs["queryset"] = obj.files.filter(user=request.user)
                else:
                    kwargs["queryset"] = File.objects.filter(user=request.user)
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def status_with_emoji(self, obj):
        emoji_map = {
            "approved": "✅",
            "cancelled": "❌",
            "pending": "⏳",
        }
        return emoji_map.get(obj.status, obj.status)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            if request.user.groups.filter(name__in=["Трейдер (Платформа)", "Мерчант"]).exists():
                kwargs["queryset"] = kwargs.get("queryset", UserAccounts.objects.all()).filter(id=request.user.id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    status_with_emoji.short_description = "Статус"
