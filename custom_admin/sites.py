from django.conf import settings
from django.contrib import admin
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.urls import path, reverse
from django.shortcuts import render
from django.utils import timezone
from django.http import HttpResponseRedirect
from UsersApp.models import UserTwoFactorAuthData
from UsersApp.views import AdminConfirmTwoFactorAuthView, AdminSetupTwoFactorAuthView
from FinanceApp.models import Orders
from django.db.models import Sum


def is_administrator(user):
    """
    Check if user is administrator using multiple criteria:
    1. Check if user is superuser
    2. Check if user is in any admin-related group
    """
    if not user.is_active:
        return False
    
    if user.is_superuser:
        return True
    
    admin_groups = ["administrator", "Admin group", "admin", "administrators"]
    return user.groups.filter(name__in=admin_groups).exists()


def dashboard_view(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect(reverse('custom_admin:login'))
    
    if not is_administrator(request.user):
        return HttpResponseRedirect(reverse('custom_admin:login'))
    
    today = timezone.now().date()
    
    qs_today = Orders.objects.filter(created_at__date=today)

    turnover_in = qs_today.filter(status="confirmed").aggregate(total=Sum("incoming_amount"))["total"] or 0
    confirmed = qs_today.filter(status="confirmed").count()
    total = qs_today.count() or 1
    conversion = round(confirmed / total * 100, 2)
    
    profit = qs_today.aggregate(sum=Sum("commission"))["sum"] or 0

    context = {
        "turnover_in": turnover_in,
        "conversion": conversion,
        "profit": profit,
        "now": timezone.now(),
    }
    return render(request, "admin/dashboard.html", context)


class CustomAdminSite(admin.AdminSite):
    site_header = "GOATX"
    site_title = "GOATX"
    index_title = "Главная"

    def get_urls(self):
        base_urlpatterns = super().get_urls()

        extra_urlpatterns = [
            path("dashboard/", self.admin_view(dashboard_view), name="dashboard"),
            path("setup-2fa/", self.admin_view(AdminSetupTwoFactorAuthView.as_view()), name="setup-2fa"),
            path("confirm-2fa/", self.admin_view(AdminConfirmTwoFactorAuthView.as_view()), name="confirm-2fa"),
        ]

        return extra_urlpatterns + base_urlpatterns

    def login(self, request, *args, **kwargs):
        if request.method != "POST":
            return super().login(request, *args, **kwargs)
        if settings.ENV_TYPE == "production":
            username = request.POST.get("username")
            two_factor_auth_data = UserTwoFactorAuthData.objects.filter(user__username=username).first()

            request.POST._mutable = True
            request.POST[REDIRECT_FIELD_NAME] = reverse("custom_admin:confirm-2fa")

            if two_factor_auth_data is None:
                request.POST[REDIRECT_FIELD_NAME] = reverse("custom_admin:setup-2fa")

            request.POST._mutable = False

        return super().login(request, *args, **kwargs)

    def has_permission(self, request):
        has_perm = super().has_permission(request)
        if not has_perm:
            return has_perm

        if settings.ENV_TYPE == "production":
            two_factor_auth_data = UserTwoFactorAuthData.objects.filter(user=request.user).first()

            allowed_paths = [reverse("custom_admin:confirm-2fa"), reverse("custom_admin:setup-2fa")]

            if request.path in allowed_paths:
                return True

            if two_factor_auth_data is not None:
                two_factor_auth_token = request.session.get("2fa_token")
                has_perm = str(two_factor_auth_data.session_identifier) == two_factor_auth_token

        return has_perm


custom_admin_site = CustomAdminSite(name="custom_admin")