from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AppealApiView

router = DefaultRouter()
router.register("", AppealApiView, basename="appeal")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "check_status/<uuid:id>/",
        AppealApiView.as_view({"get": "check_status"}),
        name="appeal-check-status",
    ),
    path(
        "add-file/<uuid:id>/",
        AppealApiView.as_view({"post": "add_file"}),
        name="appeal-add-file",
    ),
]
