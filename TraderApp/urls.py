from django.urls import path
from .views import test_trader_details, test_trader_order

urlpatterns = [
    path('test-trader-details/', test_trader_details, name='test_trader_details'),  # TODO Временно
    path('test-trader-order/', test_trader_order, name='test_trader_order'),    # TODO Временно
    
    # path('trader-details/<uuid:trader_id>/', receive_trader_details, name='receive_trader_details'),
    # path("details/", get_active_trader_details, name="get_active_trader_details"),
]
