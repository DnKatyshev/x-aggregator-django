from django.contrib import admin

from OwnerApp.models import Owner
from custom_admin.sites import custom_admin_site


@admin.register(Owner, site=custom_admin_site)
class OwnerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user_account",
        "title",
        "balance",
    )
    search_fields = ("id",)
