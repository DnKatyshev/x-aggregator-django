from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import MerchantViewSet, SubmitCreateOrderView, main_view

router = DefaultRouter()
router.register(r"", MerchantViewSet, basename="merchant")

urlpatterns = [
    # здесь же проверяем подпись и делаем POST во внутренний /api/order/
    path("submit-order/", SubmitCreateOrderView.as_view(), name="submit-order"),
    # основной роутер для мерчантов
    path("", include(router.urls)),
    path("", main_view, name="merchant-main"),

]
