from django.contrib import admin

from OwnerApp.models import Owner


@admin.register(Owner)
class OwnerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user_account",
        "title",
        "balance",
    )
    search_fields = ("id",)
