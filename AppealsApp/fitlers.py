from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from MerchantApp.models import Merchant
from TraderApp.models import Trader


class MerchantFilter(admin.SimpleListFilter):
    title = _("Мерчант")
    parameter_name = "order__merchant"

    def lookups(self, request, model_admin):
        qs = Merchant.objects.all()
        return [(m.pk, str(m)) for m in qs]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(order__merchant_id=self.value())
        return queryset


class TraderFilter(admin.SimpleListFilter):
    title = _("Платежка")
    parameter_name = "order__traders"

    def lookups(self, request, model_admin):
        qs = Trader.objects.all()
        return [(m.pk, str(m)) for m in qs]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(order__trader_id=self.value())
        return queryset
