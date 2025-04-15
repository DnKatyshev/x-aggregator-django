from django.contrib import admin
from django.utils import timezone

from TraderApp.models import Trader, TraderContract, TraderDetails


@admin.register(Trader)
class TraderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_account', 'balance', 'frozen_balance', 'reward', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['id', 'user_account__username']


@admin.register(TraderContract)
class TraderContractAdmin(admin.ModelAdmin):
    list_display = ['id', 'trader', 'direction', 'min_limit', 'max_limit', 'fee', 'created_at', 'updated_at']
    list_filter = ['trader']
    search_fields = ['id', 'trader__user_account__username', 'direction__give_away__name', 'direction__receive__name']

    def get_form(self, request, obj=None, **kwargs):
        """
        При создании нового контракта убираем поле 'requisites' из формы.
        При редактировании оставляем поле для возможности правки, если потребуется.
        """
        form = super().get_form(request, obj, **kwargs)
        if obj is None:  # Создание нового объекта
            if 'requisites' in form.base_fields:
                del form.base_fields['requisites']
        return form

    def save_model(self, request, obj, form, change):
        """
        При сохранении нового контракта автоматически выбираем подходящие реквизиты.
        """
        super().save_model(request, obj, form, change)
        if not change:
            qs = TraderDetails.objects.filter(
                currency=obj.direction.give_away,
                is_details_active=True
            )
            obj.requisites.set(qs)


@admin.register(TraderDetails)
class TraderDetailsAdmin(admin.ModelAdmin):
    list_display = ['id', 'trader', 'currency', 'card_number', 'fio', 'phone_number', 'is_details_active', 'created_at', 'updated_at']
    list_filter = ['is_details_active']
    search_fields = ['id', 'trader__user_account__username', 'currency__name', 'card_number', 'fio', 'phone_number']

    def get_form(self, request, obj=None, **kwargs):
        """
        При создании нового объекта или если реквизиты активны,
        убираем поле 'blocked_at' из формы.
        При редактировании неактивного объекта поле отображается (но в режиме read-only).
        """
        form = super().get_form(request, obj, **kwargs)
        if obj is None or obj.is_details_active:
            if 'blocked_at' in form.base_fields:
                del form.base_fields['blocked_at']
        return form

    def get_readonly_fields(self, request, obj=None):
        """
        Если объект существует и реквизиты неактивны, делаем blocked_at read-only.
        Таким образом, администратор сможет его увидеть, но не изменить вручную.
        """
        if obj and not obj.is_details_active:
            return self.readonly_fields + ('blocked_at',)
        return self.readonly_fields

    def save_model(self, request, obj, form, change):
        """
        При сохранении, если реквизиты становятся неактивными (is_details_active=False)
        и blocked_at ещё не заполнено, устанавливаем текущее время.
        """
        if not obj.is_details_active and not obj.blocked_at:
            obj.blocked_at = timezone.now()
        super().save_model(request, obj, form, change)
