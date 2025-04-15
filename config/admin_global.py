from django.contrib import admin
from django.db.models import Q

_original_get_queryset = admin.ModelAdmin.get_queryset

def patched_get_queryset(self, request):
    qs = _original_get_queryset(self, request)
    if request.user.is_superuser or request.user.groups.filter(name='Администратор').exists():
        return qs
    filters = Q()
    field_names = [field.name for field in self.model._meta.get_fields()]
    if request.user.groups.filter(name='Трейдер (Платформа)').exists() and 'trader' in field_names:
        filters |= Q(trader__user_account=request.user)
    if request.user.groups.filter(name='Мерчант').exists() and 'merchant' in field_names:
        filters |= Q(merchant__user_account=request.user)
    return qs.filter(filters) if filters else qs

admin.ModelAdmin.get_queryset = patched_get_queryset
