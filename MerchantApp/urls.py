from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import main_view, MerchantViewSet, VerifyPaymentView, SubmitCreateOrderView

router = DefaultRouter()
router.register(r'', MerchantViewSet, basename='merchant')

urlpatterns = [
    path('test-merchant/', main_view, name='merchant-test'),
    
    # 1) Сервер→сервер верификация
    path('verify-payment/', VerifyPaymentView.as_view(), name='verify-payment'),

    # 2) Новый endpoint «submit-order» — здесь же проверяем подпись и делаем POST во внутренний /api/order/
    path('submit-order/', SubmitCreateOrderView.as_view(), name='submit-order'),
    
    # 3) React-приложение
    path('', main_view, name='merchant-main'),
    path('', include(router.urls)),
]
