from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import get_active_trader_details, send_order_data, TraderDetailsViewSet

router = DefaultRouter()
router.register(r'trader-details', TraderDetailsViewSet, basename='trader_details')

urlpatterns = [
    # path("details/", get_active_trader_details, name="get_active_trader_details"),
    path("send-order/", send_order_data, name="send_order_data"),
    path('api/', include(router.urls)),
]
