from django.contrib import admin
from AppealsApp.models import Appeal, File


@admin.register(File)
class FileAdmin(admin.ModelAdmin):
    list_display = ["file", "type", "category", "side"]
    list_filter = ["type", "category", "side"]
    search_fields = ["file", "type", "category", "side"]


@admin.register(Appeal)
class AppealsAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "order",
        "invoice",
        "sum",
        "user",
        "status",
        "files_list",
        "created_datetime",
    ]
    list_filter = ["status", "order", "sum", "user"]
    search_fields = ["id", "order__id", "invoice", "sum", "user__login", "status"]
    filter_horizontal = ("files",)  # Add this line for M2M UI

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.groups.filter(name__in=["Администратор", "Support"]).exists():
            return qs
        elif (
            request.user.groups.filter(name="Трейдер (Платформа)").exists()
            or request.user.groups.filter(name="Мерчант").exists()
        ):
            return qs.filter(user=request.user)
        return qs

    def files_list(self, obj):
        return ", ".join([str(file.file) for file in obj.files.all()])

    files_list.short_description = "Files"
