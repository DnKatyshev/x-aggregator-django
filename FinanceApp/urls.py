from django.urls import path
from .views import CreateOrderView, OrderHistoryView

urlpatterns = [
    path('order/', CreateOrderView.as_view(), name='create_order'),
    path('orders/', OrderHistoryView.as_view(), name='order_history'),
]
