from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CheckSignatureView, MerchantViewSet, SubmitCreateOrderView, main_view, test_signature_page

router = DefaultRouter()
router.register(r"", MerchantViewSet, basename="merchant")

urlpatterns = [
    path("submit-order/", SubmitCreateOrderView.as_view(), name="submit-order"),
    path("check/", CheckSignatureView.as_view(), name="check-signature"),
    path("test-check/", test_signature_page),
    path("", main_view, name="merchant-main"),
    path("", include(router.urls)),
]
