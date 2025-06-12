from django.urls import path
from .views import CreateOrderView, BasicCreateOrderView, OrderUploadScreenshotView, ReceiveOrderStatus, CheckOrderView, \
    OrderWebhook
from django.views.decorators.csrf import csrf_exempt

urlpatterns = [
    path("raw/", CreateOrderView.as_view(), name="create_order_raw"),
    path("receive-status/", ReceiveOrderStatus.as_view(), name="receive_order_status"),
    path("", csrf_exempt(BasicCreateOrderView.as_view()), name="create_order"),
    path("<uuid:pk>/upload_screenshot/", OrderUploadScreenshotView.as_view(), name="upload-screenshot"),
    path("check/", CheckOrderView.as_view(), name="receive_order_status"),
    path("order_webhook/<str:order_id>/", OrderWebhook.as_view(), name="order_webhook"),
]
