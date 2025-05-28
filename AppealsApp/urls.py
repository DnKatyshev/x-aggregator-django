from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AppealsViewset

router = DefaultRouter()
router.register("", AppealsViewset, basename="appeal")

urlpatterns = [
    path("", include(router.urls)),
]
