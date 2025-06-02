from django.urls import path

from .views import BasicCreateOrderView, CheckOrderView, CreateOrderView, OrderHistoryView, receive_order_status, OrderWebhook

urlpatterns = [
    path("raw/", CreateOrderView.as_view(), name="create_order_raw"),
    path("receive-status/", receive_order_status, name="receive_order_status"),
    path("", BasicCreateOrderView.as_view(), name="create_order"),
    # path('orders/', OrderHistoryView.as_view(), name='order_history'),
    path("check/", CheckOrderView.as_view(), name="receive_order_status"),
    path("order_webhook/<str:order_id>/", OrderWebhook.as_view(), name="order_webhook"),
]
