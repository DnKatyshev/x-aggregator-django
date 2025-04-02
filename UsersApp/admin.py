from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User

from UsersApp.models import UserAccounts, UserGroup

admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(UserGroup)
class GroupAdmin(admin.ModelAdmin):
    pass


@admin.register(UserAccounts)
class UserAccountsAdmin(BaseUserAdmin):
    model = UserAccounts
    list_display = ['login', 'first_name', 'last_name', 'patronymic_name', 'email', 'is_active', 'is_confirmed', 'is_staff']
    list_filter = ['is_active', 'is_confirmed', 'is_staff']
    search_fields = ['id', 'first_name', 'last_name', 'patronymic_name', 'login', 'email']

    # Поля для редактирования пользователя
    fieldsets = (
        (None, {'fields': ('login', 'password', 'email')}),
        ('Персональная информация', {'fields': ('first_name', 'last_name', 'patronymic_name', 'birthday',)}),
        ('Статусы и права', {'fields': ('is_active', 'is_confirmed', 'is_staff', 'is_superuser', 'groups',
                                        'user_permissions')}),
    )

    # Поля для создания пользователя
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('login', 'password1', 'password2',),
        }),
        ('Дополнительная информация', {
            'fields': ('first_name', 'last_name', 'patronymic_name', 'birthday', 'email'),
        }),
        ('Статусы', {
            'fields': ('is_active', 'is_confirmed', 'is_staff', 'groups'),
        }),
    )

    ordering = ('login',)

