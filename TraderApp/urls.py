from django.urls import path
from .views import get_active_trader_details, send_order_data

urlpatterns = [
    path("details/", get_active_trader_details, name="get_active_trader_details"),
    path("send-order/", send_order_data, name="send_order_data"),
]
