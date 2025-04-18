from django.urls import path
from .views import get_active_trader_details, send_order_data, receive_trader_details, receive_order_status

urlpatterns = [
    path('orders/receive-status/', receive_order_status, name='receive_order_status'),
    path("send-order/", send_order_data, name="send_order_data"),
    path(
        'api/traders/details/<uuid:trader_id>/',
        receive_trader_details,
        name='receive_trader_details'
    ),
    path("details/", get_active_trader_details, name="get_active_trader_details"),
]

