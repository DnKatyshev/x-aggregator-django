from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AppealApiView

router = DefaultRouter()
router.register("", AppealApiView, basename="appeal")

urlpatterns = [
    path("", include(router.urls)),
]
