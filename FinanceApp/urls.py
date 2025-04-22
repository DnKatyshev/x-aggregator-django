from django.urls import path
from .views import CreateOrderView, OrderHistoryView, BasicCreateOrderView

urlpatterns = [
    path('order_r/', CreateOrderView.as_view(), name='create_order_r'),
    path('order/', BasicCreateOrderView.as_view(), name='create_order'),
    # path('orders/', OrderHistoryView.as_view(), name='order_history'),
]
