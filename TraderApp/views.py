import logging

from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets, status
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

logger = logging.getLogger(__name__)


class TraderDetailsViewSet(viewsets.ViewSet):
    """
    API для массового получения и обновления реквизитов трейдера.

    **GET /trader-details/**
    Возвращает все активные реквизиты трейдера.

    **PUT /trader-details/**
    Принимает массив реквизитов с валютой, переданной в виде кода.
    - Если объект содержит поле `id` и соответствует активному реквизиту, то он обновляется.
    - Если поле `id` отсутствует, создаётся новый реквизит.
    - Если в реквизите присутствуют лишние поля, они логируются и не сохраняются.
    - Реквизиты, ранее активные, но не указанные в запросе (по id), деактивируются.
    """

    def get_queryset(self):
        # Предполагается, что к объекту трейдера можно обратиться через request.user.trader
        trader = self.request.user.trader
        return TraderDetails.objects.filter(trader=trader, is_details_active=True)

    def list(self, request):
        """
        Получение списка активных реквизитов трейдера.
        """
        qs = self.get_queryset()
        serializer = TraderDetailsSerializer(qs, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        request_body=TraderDetailsSerializer(many=True),
        responses={200: "Ответ содержит списки добавленных, обновлённых и не сохранённых реквизитов"}
    )
    def update(self, request):
        """
        Массовое создание реквизитов трейдера.

        Обработка:
          - Все объекты в запросе воспринимаются как новые (id никогда не передаётся).
          - Для каждого элемента выполняется валидация, требующая наличие хотя бы одного из полей:
            card_number, phone_number или extra_field.
          - Если элемент проходит валидацию, создаётся новый реквизит, а если нет – возвращается ошибка для этого элемента.
          - Лишние поля логируются, но не сохраняются.
          - После обработки новых записей, все ранее активные реквизиты, которых нет среди новых, деактивируются.

        **Пример запроса (PUT):**
        ```json
        [
            {
                "currency": "RUB",
                "card_number": "1234 5678 9012 3456",
                "fio": "Иванов Иван Иванович",
                "extra_field": "Дополнительные данные"
            },
            {
                "currency": "USD",
                "fio": "Петров Петр Петрович",
                "phone_number": "+71234567890"
            }
        ]
        ```
        """
        trader = self.request.user.trader
        payload = request.data

        added = []
        failed = []
        new_ids = []
        # Получаем список изначально активных записей для последующей деактивации
        old_active_qs = self.get_queryset()
        old_ids = list(old_active_qs.values_list('id', flat=True))

        with transaction.atomic():
            for item in payload:
                serializer = TraderDetailsSerializer(data=item, context={'trader': trader})
                if serializer.is_valid():
                    instance = serializer.save()
                    added.append(serializer.data)
                    new_ids.append(instance.id)
                else:
                    failed.append({"item": item, "error": serializer.errors})
            # Деактивируем ранее активные реквизиты, которых нет среди вновь созданных
            TraderDetails.objects.filter(trader=trader, is_details_active=True).exclude(id__in=new_ids).update(
                is_details_active=False,
                blocked_at=timezone.now()
            )

        response_data = {
            "added": added,
            "failed": failed
        }
        return Response(response_data, status=status.HTTP_200_OK)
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
                        "card_number": "4212-3456-7890-1234",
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

