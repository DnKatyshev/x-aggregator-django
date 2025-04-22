from django.urls import path
from .views import (
    get_active_trader_details,
    receive_trader_details,
    receive_order_status,
    test_trader_details,
    test_trader_order,
    send_order_data,
)

urlpatterns = [
    path("orders/receive-status/", receive_order_status, name="receive_order_status"),
    path("send-order/", send_order_data, name="send_order_data"),
    path(
        "api/traders/details/<uuid:trader_id>/",
        receive_trader_details,
        name="receive_trader_details",
    ),
    path("details/", get_active_trader_details, name="get_active_trader_details"),
    path("test-trader-details/", test_trader_details, name="test_trader_details"),
    path("test-trader-order/", test_trader_order, name="test_trader_order"),
]
