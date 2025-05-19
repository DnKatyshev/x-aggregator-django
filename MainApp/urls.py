from rest_framework.routers import DefaultRouter

from MainApp.views import CurrencyViewSet

router = DefaultRouter()
router.register(r"currencies", CurrencyViewSet, basename="currencies")

urlpatterns = router.urls
