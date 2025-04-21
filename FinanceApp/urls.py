from django.urls import path
from .views import CreateOrderView, OrderHistoryView, BasicCreateOrderView, receive_order_status

urlpatterns = [
    path('order_raw/', CreateOrderView.as_view(), name='create_order_raw'),
    path('order/', BasicCreateOrderView.as_view(), name='create_order'),
    path('orders/receive-status/', receive_order_status, name='receive_order_status'),

    # path('orders/', OrderHistoryView.as_view(), name='order_history'),
]
