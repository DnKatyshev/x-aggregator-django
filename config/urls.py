from django.conf.urls.static import static
from django.urls import path, include
from django.views.generic import RedirectView
from config import settings
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework import permissions
from custom_admin.sites import custom_admin_site

schema_view = get_schema_view(
    openapi.Info(
        title="API Документация",
        default_version="v1",
        description="Документация API проекта",
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)


api_patterns = [path("order/", include("FinanceApp.urls")), path("appeals/", include("AppealsApp.urls")), path("data/", include("MainApp.urls"))]

urlpatterns = [
    path("api/", include(api_patterns)),
    path("swagger/", schema_view.with_ui("swagger", cache_timeout=0), name="schema-swagger-ui"),
    path("redoc/", schema_view.with_ui("redoc", cache_timeout=0), name="schema-redoc"),
    path("favicon.ico", RedirectView.as_view(url="/static/favicon.ico", permanent=True)),

    # React + DRF merchant routes under /merchant/
    path('merchant/', include('MerchantApp.urls')),
    path("admin/", custom_admin_site.urls),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)