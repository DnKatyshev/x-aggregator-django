import hashlib
from django.shortcuts import render
from MerchantApp.models import Merchant
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Orders
from .serializers import OrdersSerializer
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

# ------------------------
# Эндпоинты по заявкам
# ------------------------

# Эндпоинт для создания заявки
class CreateOrderView(APIView):
    @swagger_auto_schema(
        operation_summary="Создание заявки",
        operation_description=(
            "Создает заявку от имени мерчанта с валидацией подписи. "
            "Поля: currency (валюта платежа, например, RUB), merchant (ID мерчанта), "
            "invid (уникальный идентификатор заказа), sum (сумма платежа), bank (банк или выбранный платежный метод), "
            "signature (SHA256 подпись, вычисляемая как hash('sha256', '{login}:{sum}:{invid}:{api_key}')). "
            "Дополнительно поле operation (тип операции: Пополнение) и card (номер карты получателя при выводе) могут быть переданы."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['currency', 'merchant', 'invid', 'sum', 'bank', 'signature'],
            properties={
                'currency': openapi.Schema(type=openapi.TYPE_STRING, description='Валюта платежа, например, RUB'),
                'merchant': openapi.Schema(type=openapi.TYPE_STRING, description='ID мерчанта'),
                'invid': openapi.Schema(type=openapi.TYPE_STRING, description='Уникальный идентификатор заказа'),
                'sum': openapi.Schema(type=openapi.TYPE_STRING, description='Сумма платежа'),
                'bank': openapi.Schema(type=openapi.TYPE_STRING, description='Банк или выбранный платежный метод'),
                'signature': openapi.Schema(type=openapi.TYPE_STRING, description='SHA256 подпись для проверки подлинности'),
                'operation': openapi.Schema(type=openapi.TYPE_STRING, description='Тип операции (Пополнение или Вывод)', default="Пополнение"),
                'card': openapi.Schema(type=openapi.TYPE_STRING, description='Номер карты получателя (при Выводе)', default="")
            }
        ),
        responses={
            201: openapi.Response(description="Заявка успешно создана"),
            400: openapi.Response(description="Ошибка валидации или неверная сигнатура"),
            404: openapi.Response(description="Мерчант не найден")
        },
        tags=["Orders"]
    )
    def post(self, request):
        data = request.data
        
        # Проверяем наличие необходимых полей
        required_fields = ['currency', 'merchant', 'invid', 'sum', 'bank', 'signature']
        for field in required_fields:
            if field not in data:
                return Response({field: 'Обязательно для заполнения'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Получаем объект мерчанта
        try:
            merchant = Merchant.objects.get(id=data['merchant'])
        except Merchant.DoesNotExist:
            return Response({'merchant': 'Мерчант не найден'}, status=status.HTTP_404_NOT_FOUND)

        # Доступ к user_account
        user_account = merchant.user_account

        # Получаем api_key и login
        api_key = user_account.api_key
        login = user_account.login

        # Проверяем подпись
        signature_calculated = hashlib.sha256(f"{login}:{data['sum']}:{data['invid']}:{api_key}".encode()).hexdigest()
        if signature_calculated != data['signature']:
            return Response({'signature': 'Неверная сигнатура'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = OrdersSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# Эндпоинт для просмотра истории заявок
class OrderHistoryView(APIView):
    @swagger_auto_schema(
        operation_summary="Просмотр истории заявок",
        operation_description="Возвращает список всех заявок.",
        responses={
            200: openapi.Response(description="Список заявок"),
        },
        tags=["Orders"]
    )
    def get(self, request):
        orders = Orders.objects.all()
        serializer = OrdersSerializer(orders, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
