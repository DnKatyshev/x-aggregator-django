from rest_framework.response import Response
from rest_framework.decorators import api_view
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
import requests
from .models import TraderDetails, TraderContract, Directions, Trader
from .serializer import TraderDetailsSerializer
from rest_framework import status
from utils.authentication import APIKeyAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes

# Эндпоинт для передачи реквизитов трейдера по нужному направлению
@swagger_auto_schema(
    method='get',
    operation_summary="Получение активных реквизитов трейдера",
    operation_description=(
        "Эндпоинт возвращает реквизиты трейдеров, активных для заданного направления. "
        "Передается параметр 'direction_id' в GET-запросе."
    ),
    manual_parameters=[
        openapi.Parameter(
            'direction_id', openapi.IN_QUERY,
            description="ID направления (обязательно)",
            type=openapi.TYPE_STRING
        )
    ],
    responses={
        200: openapi.Response(
            description="Список активных реквизитов трейдера",
            examples={
                "application/json": [
                    {
                        "fio": "Иванова Мария Ивановна",
                        "card_number": "12-3456-7890-1234",
                        "phone_number": "+79001234567"
                    }
                ]
            }
        ),
        400: openapi.Response(description="Ошибка: отсутствует параметр direction_id"),
        404: openapi.Response(description="Ошибка: неверный direction_id")
    },
    tags=["Trader"]
)

@api_view(['GET'])
def get_active_trader_details(request):
    direction_id = request.GET.get("direction_id")
    if not direction_id:
        return Response({"error": "direction_id is required"}, status=400)

    try:
        direction = Directions.objects.get(id=direction_id)
    except Directions.DoesNotExist:
        return Response({"error": "Invalid direction_id"}, status=404)

    active_traders = TraderContract.objects.filter(direction=direction).values_list("trader", flat=True)
    active_details = TraderDetails.objects.filter(is_details_active=True, trader__id__in=active_traders)

    data = [
        {"fio": detail.fio, "card_number": detail.card_number, "phone_number": detail.phone_number}
        for detail in active_details
    ]

    return Response(data)


# Эндпоинт для передачи данных по новой заявке (передаем валюты)
@swagger_auto_schema(
    method='post',
    operation_summary="Отправка данных заявки",
    operation_description=(
        "Эндпоинт для передачи данных заявки трейдеру через callback адрес. "
        "Принимает 'trader_id' и 'order_data' в теле запроса."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["trader_id", "order_data"],
        properties={
            "trader_id": openapi.Schema(type=openapi.TYPE_STRING, description="ID трейдера"),
            "order_data": openapi.Schema(type=openapi.TYPE_OBJECT, description="Данные заявки в формате JSON")
        }
    ),
    responses={
        200: openapi.Response(description="Заявка успешно отправлена"),
        400: openapi.Response(description="Ошибка: отсутствуют trader_id и order_data, либо трейдер не имеет callback адреса"),
        404: openapi.Response(description="Ошибка: трейдер не найден"),
        500: openapi.Response(description="Ошибка при отправке заявки")
    },
    tags=["Trader"]
)
@api_view(["POST"])
def send_order_data(request):
    trader_id = request.data.get("trader_id")
    order_data = request.data.get("order_data")

    if not trader_id or not order_data:
        return Response({"error": "trader_id and order_data are required"}, status=400)

    try:
        trader = Trader.objects.get(id=trader_id)
        if not trader.address_sent:
            return Response({"error": "Trader has no address_sent callback"}, status=400)
    except Trader.DoesNotExist:
        return Response({"error": "Trader not found"}, status=404)

    response = requests.post(trader.address_sent, json=order_data)

    if response.status_code == 200:
        return Response({"message": "Order sent successfully"})
    return Response({"error": "Failed to send order"}, status=500)


@api_view(['POST'])
@authentication_classes([APIKeyAuthentication])
@permission_classes([])  # без DRF‑пользователя
def receive_trader_details(request, trader_id):
    """
    Принимает список реквизитов для заданного трейдера и сохраняет их.
    """
    # 1) Проверяем, что трейдер существует
    try:
        trader = Trader.objects.get(id=trader_id)
    except Trader.DoesNotExist:
        return Response(
            {"error": "Трейдер не найден"},
            status=status.HTTP_404_NOT_FOUND
        )

    # 2) Проверяем, что пришёл список
    data = request.data
    if not isinstance(data, list):
        return Response(
            {"error": "Ожидается JSON‑массив объектов"},
            status=status.HTTP_400_BAD_REQUEST
        )

    created_ids = []
    errors = []

    # 3) Валидация и сохранение каждого объекта
    for idx, item in enumerate(data):
        serializer = TraderDetailsSerializer(data=item)
        if serializer.is_valid():
            detail = serializer.save(trader=trader)
            created_ids.append(str(detail.id))
        else:
            errors.append({
                "index": idx,
                "errors": serializer.errors
            })

    # 4) Если есть ошибки — отдадим 400 с деталями
    if errors:
        return Response(
            {"errors": errors},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 5) Всё ок — 201 Created
    return Response(
        {
            "message": "Реквизиты успешно сохранены",
            "created_ids": created_ids
        },
        status=status.HTTP_201_CREATED
    )

#check if zayvka vypolneno in Trader add url to send merchant