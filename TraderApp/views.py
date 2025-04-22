import logging
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import viewsets, status
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)

from FinanceApp.utils import check_order_status
from utils.authentication import APIKeyAuthentication
import httpx
from asgiref.sync import sync_to_async
import asyncio
from django.shortcuts import get_object_or_404
from FinanceApp.models import Orders

from .models import TraderDetails, TraderContract, Directions, Trader
from .serializer import TraderDetailsSerializer

logger = logging.getLogger(__name__)


class TraderDetailsViewSet(viewsets.ViewSet):
    """
    API для массового получения и обновления реквизитов трейдера.
    """

    def get_queryset(self):
        # Синхронный, но мы будем вызывать его через sync_to_async
        trader = self.request.user.trader
        return TraderDetails.objects.filter(trader=trader, is_details_active=True)

    async def list(self, request):
        """
        Получение списка активных реквизитов трейдера.
        """
        qs = await TraderDetails.objects.filter(
            trader=request.user.trader, is_details_active=True
        ).aall()
        serializer = TraderDetailsSerializer(qs, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        request_body=TraderDetailsSerializer(many=True),
        responses={
            200: "Ответ содержит списки добавленных и не сохранённых реквизитов"
        },
    )
    async def update(self, request):
        """
        Массовое создание/обновление реквизитов трейдера.
        """
        result = await sync_to_async(self._update_sync)(request)
        return Response(result, status=status.HTTP_200_OK)

    def _update_sync(self, request):
        trader = request.user.trader
        payload = request.data

        added = []
        failed = []
        new_ids = []

        # Получаем ранее активные
        old_qs = self.get_queryset()
        old_ids = list(old_qs.values_list("id", flat=True))

        with transaction.atomic():
            for item in payload:
                serializer = TraderDetailsSerializer(
                    data=item, context={"trader": trader}
                )
                if serializer.is_valid():
                    inst = serializer.save()
                    added.append(serializer.data)
                    new_ids.append(inst.id)
                else:
                    failed.append({"item": item, "error": serializer.errors})

            # Деактивируем старые, не вошедшие в новый список
            TraderDetails.objects.filter(trader=trader, is_details_active=True).exclude(
                id__in=new_ids
            ).update(is_details_active=False, blocked_at=timezone.now())

        return {"added": added, "failed": failed}


@swagger_auto_schema(
    method="get",
    operation_summary="Получение активных реквизитов трейдера",
    manual_parameters=[
        openapi.Parameter(
            "direction_id",
            openapi.IN_QUERY,
            description="ID направления (обязательно)",
            type=openapi.TYPE_STRING,
        )
    ],
    responses={
        200: openapi.Response(
            description="Список активных реквизитов трейдера",
            examples={
                "application/json": [
                    {
                        "fio": "Иванова Мария",
                        "card_number": "4212-3456-7890-1234",
                        "phone_number": "+79001234567",
                    }
                ]
            },
        ),
        400: openapi.Response(description="Ошибка: отсутствует параметр direction_id"),
        404: openapi.Response(description="Ошибка: неверный direction_id"),
    },
    tags=["Trader"],
)
@api_view(["GET"])
async def get_active_trader_details(request):
    direction_id = request.GET.get("direction_id")
    if not direction_id:
        return Response(
            {"error": "direction_id is required"}, status=status.HTTP_400_BAD_REQUEST
        )

    try:
        direction = await Directions.objects.aget(id=direction_id)
    except Directions.DoesNotExist:
        return Response(
            {"error": "Invalid direction_id"}, status=status.HTTP_404_NOT_FOUND
        )

    trader_ids = (
        await TraderContract.objects.filter(direction=direction)
        .values_list("trader", flat=True)
        .alist()
    )

    details = await TraderDetails.objects.filter(
        is_details_active=True, trader__id__in=trader_ids
    ).aall()

    data = [
        {"fio": d.fio, "card_number": d.card_number, "phone_number": d.phone_number}
        for d in details
    ]
    return Response(data)


@swagger_auto_schema(
    method="post",
    operation_summary="Отправка данных заявки",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["trader_id", "order_data"],
        properties={
            "trader_id": openapi.Schema(
                type=openapi.TYPE_STRING, description="ID трейдера"
            ),
            "order_data": openapi.Schema(
                type=openapi.TYPE_OBJECT, description="Данные заявки"
            ),
        },
    ),
    responses={
        200: openapi.Response(
            description="Заявка успешно отправлена",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "message": openapi.Schema(
                        type=openapi.TYPE_STRING, description="Успех"
                    )
                },
            ),
        ),
        400: openapi.Response(
            description="Ошибка: нет trader_id/order_data или нет callback URL",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "error": openapi.Schema(
                        type=openapi.TYPE_STRING, description="Описание ошибки"
                    )
                },
            ),
        ),
        404: openapi.Response(
            description="Трейдер не найден",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "error": openapi.Schema(
                        type=openapi.TYPE_STRING, description="Описание ошибки"
                    )
                },
            ),
        ),
        500: openapi.Response(
            description="Ошибка при отправке заявки",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "error": openapi.Schema(
                        type=openapi.TYPE_STRING, description="Описание ошибки"
                    )
                },
            ),
        ),
    },
    tags=["Trader"],
)
@api_view(["POST"])
async def send_order_data(request):
    """
    Отправка данных заявки трейдеру и запуск проверки статуса
    """
    trader_id = request.data.get("trader_id")
    order_data = request.data.get("order_data")
    if not trader_id or not order_data:
        return Response(
            {"error": "trader_id and order_data are required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        trader = await Trader.objects.aget(id=trader_id)
    except Trader.DoesNotExist:
        return Response({"error": "Trader not found"}, status=status.HTTP_404_NOT_FOUND)

    if not trader.address_sent:
        return Response(
            {"error": "Trader has no callback URL"}, status=status.HTTP_400_BAD_REQUEST
        )

    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(trader.address_sent, json=order_data, timeout=10)
        except Exception as e:
            logger.error(f"Ошибка при отправке заявки трейдеру: {e}")
            return Response(
                {"error": "Failed to send order"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    if resp.status_code == 200:
        order_id = order_data.get("id")
        try:
            order_id = int(order_id)
            asyncio.create_task(check_order_status(order_id))
        except (TypeError, ValueError):
            logger.error(f"Невалидный ID заявки для проверки статуса: {order_id}")
        return Response({"message": "Order sent successfully"})

    return Response(
        {"error": "Failed to send order"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
    )


@api_view(["POST"])
def receive_order_status(request):
    """
    Endpoint для приёма статуса заявки от трейдера
    Ожидает JSON: {"order_id": "<UUID>", "status": "COMPLETED"}
    """
    order_id = request.data.get("order_id")
    status_value = request.data.get("status")
    if not order_id or not status_value:
        return Response(
            {"error": "order_id и status обязательны"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    order = get_object_or_404(Orders, id=order_id)
    # Здесь мне нужно добавить проверку, что request.user == order.trader.user_account или APIKey
    order.status = status_value
    order.save()  # Сигнал order_completed_handler отправит callback мерчанту
    return Response({"message": "Статус обновлён"}, status=status.HTTP_200_OK)


@swagger_auto_schema(
    method="post",
    operation_summary="Приём реквизитов трейдера",
    operation_description=(
        "Принимает список реквизитов для трейдера и сохраняет их. "
        "Если какой‑то объект некорректен — вернёт 400 с деталями ошибок."
    ),
    manual_parameters=[
        openapi.Parameter(
            name="trader_id",
            in_=openapi.IN_PATH,
            description="UUID трейдера",
            type=openapi.TYPE_STRING,
            required=True,
        )
    ],
    request_body=TraderDetailsSerializer(many=True),
    responses={
        201: openapi.Response(
            description="Реквизиты успешно сохранены",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "message": openapi.Schema(type=openapi.TYPE_STRING),
                    "created_ids": openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(type=openapi.TYPE_STRING),
                    ),
                },
            ),
        ),
        400: openapi.Response(
            description="Ошибка: неверный формат данных или валидация не пройдена"
        ),
        404: openapi.Response(description="Ошибка: трейдер не найден"),
    },
    tags=["Trader"],
)
@api_view(["POST"])
@authentication_classes([APIKeyAuthentication])
@permission_classes([])  # без DRF‑пользователя
async def receive_trader_details(request, trader_id):
    """
    Принимает список реквизитов для заданного трейдера и сохраняет их.
    """
    # 1) Проверяем, что трейдер существует
    try:
        trader = await Trader.objects.aget(id=trader_id)
    except Trader.DoesNotExist:
        return Response(
            {"error": "Трейдер не найден"}, status=status.HTTP_404_NOT_FOUND
        )

    # 2) Проверяем, что пришёл список
    data = request.data
    if not isinstance(data, list):
        return Response(
            {"error": "Ожидается JSON‑массив объектов"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    created_ids = []
    errors = []

    # 3) Валидация и сохранение каждого объекта
    for idx, item in enumerate(data):
        serializer = TraderDetailsSerializer(data=item)
        if serializer.is_valid():
            detail = await sync_to_async(serializer.save)(trader=trader)
            created_ids.append(str(detail.id))
        else:
            errors.append({"index": idx, "errors": serializer.errors})

    # 4) Если есть ошибки — отдадим 400 с деталями
    if errors:
        return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)

    # 5) Всё ок — 201 Created
    return Response(
        {"message": "Реквизиты успешно сохранены", "created_ids": created_ids},
        status=status.HTTP_201_CREATED,
    )


@csrf_exempt
def test_trader_details(request):  # TODO времено
    """
    Всегда возвращает один и тот же набор реквизитов
    """
    return JsonResponse(
        {
            "card_number": "1234 5678 9012 3456",
            "fio": "Иванов Иван Иванович",
            "phone_number": "+79001234567",
        }
    )


@csrf_exempt
def test_trader_order(request):  # TODO времено
    """
    Всегда возвращает один и тот же ответ
    """
    return JsonResponse({"message": "Ok"})
