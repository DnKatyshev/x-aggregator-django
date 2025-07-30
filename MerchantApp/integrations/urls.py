from django.urls import path

from MerchantApp.integrations.honeymoney import HoneyMoneyView
from MerchantApp.integrations.wellbit import WellbitCreateView, WellbitGetView, WellbitStatusView

urlpatterns = [
    path("wellbit/payment/create", WellbitCreateView.as_view(), name="integration-payment-create"),
    path("wellbit/payment/get", WellbitGetView.as_view(), name="integration-payment-get"),
    path("wellbit/payment/status", WellbitStatusView.as_view(), name="integration-payment-status"),
    path("hm/v1/<str:transaction>/<str:key>", HoneyMoneyView.as_view(), name="integration-payment-handler"),
]
