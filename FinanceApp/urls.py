from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from .views import BasicCreateOrderView, CheckOrderView, CreateOrderView, OrderUploadScreenshotView, OrderWebhook, ReceiveOrderStatus, Webhook

urlpatterns = [
    path("raw", CreateOrderView.as_view(), name="create_order_raw"),
    path("raw/", CreateOrderView.as_view(), name="create_order_raw"),
    path("receive-status", ReceiveOrderStatus.as_view(), name="receive_order_status"),
    path("receive-status/", ReceiveOrderStatus.as_view(), name="receive_order_status"),
    path("", csrf_exempt(BasicCreateOrderView.as_view()), name="create_order"),
    path("<uuid:pk>/upload_screenshot/", OrderUploadScreenshotView.as_view(), name="upload-screenshot"),
    path("check/", CheckOrderView.as_view(), name="order_status"),
    path("order_webhook/<str:order_id>", OrderWebhook.as_view(), name="order_webhook"),
    path("order_webhook/<str:order_id>/", OrderWebhook.as_view(), name="order_webhook"),
    path("webhook/<str:trader>", Webhook.as_view(), name="webhook"),
    path("webhook/<str:trader>/", Webhook.as_view(), name="webhook"),
]
