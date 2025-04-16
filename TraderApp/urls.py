from django.urls import path
from .views import get_active_trader_details, send_order_data, receive_trader_details

urlpatterns = [
    path("send-order/", send_order_data, name="send_order_data"),
    path(
        'api/traders/details/<uuid:trader_id>/',
        receive_trader_details,
        name='receive_trader_details'
    ),
    path("details/", get_active_trader_details, name="get_active_trader_details"),
]

urlpatterns = [
    # path("details/", get_active_trader_details, name="get_active_trader_details"),
    path("send-order/", send_order_data, name="send_order_data"),
    path(
        'api/traders/details/<uuid:trader_id>',
        receive_trader_details,
        name='receive_trader_details'
    ),
]
