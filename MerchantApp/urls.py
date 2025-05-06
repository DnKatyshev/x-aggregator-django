# MerchantApp/urls.py
from django.urls import path
from .views import main_view, available_contracts

urlpatterns = [
    path('', main_view, name='merchant-main'),
    path('contracts/', available_contracts, name='merchant-contracts')
]
