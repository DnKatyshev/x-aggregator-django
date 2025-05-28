from django.contrib import admin

from custom_admin.sites import custom_admin_site
from OwnerApp.models import Owner


@admin.register(Owner, site=custom_admin_site)
class OwnerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user_account",
        "title",
        "balance",
    )
    search_fields = ("id",)
