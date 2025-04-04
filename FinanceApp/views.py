from django.shortcuts import render
from MerchantApp.models import Merchant
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Orders
from .serializers import OrdersSerializer
import hashlib

# Эндпоинт для создания заявки
class CreateOrderView(APIView):
    def post(self, request):
        # Получаем данные из запроса
        data = request.data
        
        # Пример: проверяем наличие необходимых полей
        required_fields = ['currency', 'merchant', 'invid', 'sum', 'bank', 'signature']
        for field in required_fields:
            if field not in data:
                return Response({field: 'Обязательно для заполнения'}, status=status.HTTP_400_BAD_REQUEST)
        
        #currency check, currecny in MerchantContract, in direction, give_away is currency  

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
    def get(self, request):
        orders = Orders.objects.all()
        serializer = OrdersSerializer(orders, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

