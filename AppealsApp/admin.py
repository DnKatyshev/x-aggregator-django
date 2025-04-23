from django.contrib import admin
from AppealsApp.models import Appeal, File
from django.contrib import messages
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import redirect, render
from django import forms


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

    def has_action_permission(self, request):
        return request.user.groups.filter(name__in=["Администратор", "Support"]).exists()

    def approve_with_sum(self, request, queryset):
        if not self.has_action_permission(request):
            self.message_user(request, "Недостаточно прав.", level=messages.ERROR)
            return

        if "apply" in request.POST:
            form = UpdateSumForm(request.POST)
            if form.is_valid():
                new_sum = form.cleaned_data["new_sum"]
                count = 0
                for appeal in queryset:
                    appeal.sum = new_sum
                    appeal.status = Appeal.Status.APPROVED
                    appeal.save()
                    count += 1
                self.message_user(request, f"Подтверждено {count} аппеляций.")
                return redirect(request.get_full_path())
        else:
            form = UpdateSumForm(initial={"_selected_action": request.POST.getlist(admin.ACTION_CHECKBOX_NAME)})

        return render(request, "admin/approve_with_sum.html", {
            "appeals": queryset,
            "form": form,
            "title": "Подтвердить с иной суммой"
        })

    approve_with_sum.short_description = "✅ Подтвердить с новой суммой"

    def extend_expiration(self, request, queryset):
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
                self.message_user(request, f"Продлено {count} аппеляций.")
                return redirect(request.get_full_path())
        else:
            form = ExtendExpirationForm(initial={"_selected_action": request.POST.getlist(admin.ACTION_CHECKBOX_NAME)})

        return render(request, "admin/extend_expiration.html", {
            "appeals": queryset,
            "form": form,
            "title": "Продлить срок действия"
        })

    extend_expiration.short_description = "⏳ Продлить срок действия"

    def reject_appeal(self, request, queryset):
        if not self.has_action_permission(request):
            self.message_user(request, "Недостаточно прав.", level=messages.ERROR)
            return
        count = queryset.update(status=Appeal.Status.CANCELLED)
        self.message_user(request, f"Отклонено {count} аппеляций.")

    reject_appeal.short_description = "❌ Отклонить аппеляции"

    # Подключаем шаблоны
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path("approve_with_sum/", self.admin_site.admin_view(self.approve_with_sum)),
            path("extend_expiration/", self.admin_site.admin_view(self.extend_expiration)),
        ]
        return custom_urls + urls 