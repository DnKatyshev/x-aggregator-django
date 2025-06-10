from django.urls import path
from .views import CreateOrderView, OrderHistoryView, BasicCreateOrderView, OrderUploadScreenshotView, receive_order_status
from django.views.decorators.csrf import csrf_exempt
from .views import CreateOrderView, OrderHistoryView, BasicCreateOrderView, receive_order_status, CheckOrderView

from .views import BasicCreateOrderView, CheckOrderView, CreateOrderView, OrderHistoryView, receive_order_status, OrderWebhook

urlpatterns = [
    path("raw/", CreateOrderView.as_view(), name="create_order_raw"),
    path("receive-status/", receive_order_status, name="receive_order_status"),
    path("", csrf_exempt(BasicCreateOrderView.as_view()), name="create_order"),
    path("<uuid:pk>/upload_screenshot/", OrderUploadScreenshotView.as_view(), name="upload-screenshot"),
    # path('orders/', OrderHistoryView.as_view(), name='order_history'),
    path("check/", CheckOrderView.as_view(), name="receive_order_status"),
    path("order_webhook/<str:order_id>/", OrderWebhook.as_view(), name="order_webhook"),
]
