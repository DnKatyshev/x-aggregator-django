from django.conf.urls.static import static
from django.urls import include, path
from django.views.generic import RedirectView
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

from config import settings
from config.settings import ENV_TYPE
from custom_admin.sites import custom_admin_site
from TraderApp.views import test_trader_details, test_trader_order

schema_view = get_schema_view(
    openapi.Info(
        title="API Документация",
        default_version="v1",
        description="Документация API проекта",
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

api_patterns = [
    path("order/", include("FinanceApp.urls")),
    path("appeals/", include("AppealsApp.urls")),
    path("data/", include("MainApp.urls")),
]

urlpatterns = [
    path("", include("MerchantApp.integrations.urls")),
    path("api/", include(api_patterns)),
    path("swagger/", schema_view.with_ui("swagger", cache_timeout=0), name="schema-swagger-ui"),
    # path("favicon.ico", RedirectView.as_view(url="/static/favicon.ico", permanent=True)),
    # React + DRF merchant routes under /merchant/
    path("redoc/", schema_view.with_ui("redoc", cache_timeout=0), name="schema-redoc"),
    path("merchant/", include("MerchantApp.urls")),
    path("admin/", custom_admin_site.urls),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if ENV_TYPE == "development":
    urlpatterns += [
        path("test-trader-details/", test_trader_details, name="test_trader_details"),  # TODO Временно
        path("test-trader-order/", test_trader_order, name="test_trader_order"),  # TODO Временно
    ]
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
