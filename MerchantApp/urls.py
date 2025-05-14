from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import main_view, MerchantViewSet

# DRF router для API
router = DefaultRouter()
# Регистрация пустого префикса, т.к. корневая точка включает этот urls.py под /merchant/
router.register(r'', MerchantViewSet, basename='merchant')

urlpatterns = [
    # React frontend entry point
    path('', main_view, name='merchant-main'),
    # DRF API routes: '', '<pk>/', '<pk>/contracts/'
    path('', include(router.urls)),
]