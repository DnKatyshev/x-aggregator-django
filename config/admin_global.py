from django.contrib import admin
from django.db.models import Q

from UsersApp.models import UserGroup

_original_get_queryset = admin.ModelAdmin.get_queryset


def patched_get_queryset(self, request):
    qs = _original_get_queryset(self, request)
    if (
        request.user.is_superuser
        or request.user.groups.filter(name=UserGroup.Groups.ADMIN).exists()
    ):
        return qs
    filters = Q()
    field_names = [field.name for field in self.model._meta.get_fields()]
    if (
        request.user.groups.filter(name=UserGroup.Groups.PLATFORM).exists()
        and "trader" in field_names
    ):
        filters |= Q(trader__user_account=request.user)
    if (
        request.user.groups.filter(name=UserGroup.Groups.MERCHANT).exists()
        and "merchant" in field_names
    ):
        filters |= Q(merchant__user_account=request.user)
    return qs.filter(filters) if filters else qs


admin.ModelAdmin.get_queryset = patched_get_queryset
