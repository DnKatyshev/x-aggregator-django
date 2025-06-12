import base64
import hashlib
import io
import json
import logging
import random

import qrcode
from django.forms import model_to_dict
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views import View
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from MerchantApp.models import Merchant, MerchantContracts
from TraderApp.integrations import XPayments, XPaymentsDataMap
from .models import Deposit, Orders, Trader
from .serializers import OrdersSerializer, BasicOrdersSerializer, OrderScreenshotSerializer
from .tasks import check_deposit_task
from .webhook import WEBHOOK_HANDLERS

# from .models import WebhookService
from rest_framework.decorators import api_view
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser

logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")

# Список кошельков для пополнения
WALLET_LIST = [
    "THqonBiQzdfKAhZbeBJKLnuB3kaQSNYGJM",
]


class DepositCreateView(View):
    """
    Вьюшка для создания депозита:
      - Принимает POST-запрос с полями: trader_id, amount, deposit_type.
      - Выбирает один из кошельков из списка и генерирует для него QR код.
      - Создаёт заявку на депозит, сохраняя выбранный кошелек.
      - Запускает задачу Celery для проверки поступления средств.
    """

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
            trader_id = data.get("trader_id")
            amount = data.get("amount")
            deposit_type = data.get("deposit_type")

            if not trader_id or amount is None or not deposit_type:
                return JsonResponse(
                    {"status": "error", "message": "Необходимые поля отсутствуют"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            trader = get_object_or_404(Trader, pk=trader_id)

            # Выбираем случайный кошелек из списка
            wallet_address = random.choice(WALLET_LIST)

            # Проверка на дубликат: есть ли уже такой депозит за последний час
            one_hour_ago = timezone.now() - timezone.timedelta(hours=1)
            exists = Deposit.objects.filter(
                wallet_address=wallet_address,
                amount=amount,
                created_at__gte=one_hour_ago,
            ).exists()

            if exists:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "Такой депозит уже существует. Подождите или измените сумму.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Создаем запись депозита
            deposit = Deposit.objects.create(
                trader=trader,
                amount=amount,
                deposit_type=deposit_type,
                target_wallet=wallet_address,
                status=False,
            )

            # Генерируем QR код для выбранного кошелька
            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data(wallet_address)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            qr_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

            # Запускаем задачу Celery для проверки поступления средств
            check_deposit_task.delay(str(deposit.id))

            return JsonResponse(
                {
                    "status": "success",
                    "deposit_id": str(deposit.id),
                    "wallet_address": wallet_address,
                    "qr_code": qr_base64,
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return JsonResponse(
                {"status": "error", "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


# ------------------------
# Эндпоинты по заявкам
# ------------------------


# Эндпоинт для создания заявки
@method_decorator(csrf_exempt, name="dispatch")
class CreateOrderView(APIView):
    @swagger_auto_schema(
        operation_summary="Создание заявки",
        operation_description=(
            "Создает заявку от имени мерчанта с валидацией подписи. \n"
            "Поля: \ncurrency (валюта платежа, например, RUB), \nmerchant (ID мерчанта), "
            "\ninvid (уникальный идентификатор заказа), \nsum (сумма платежа), \nbank (банк или выбранный платежный метод), "
            "\nsignature (SHA256 подпись, вычисляемая как hash('sha256', '{login}:{sum}:{invid}:{api_key}')). "
            "\nДополнительно поле operation (тип операции: Пополнение) и card (номер карты получателя при выводе) могут быть переданы."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["currency", "merchant", "invid", "sum", "bank", "signature"],
            properties={
                "currency": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Валюта платежа, например, RUB",
                ),
                "merchant": openapi.Schema(type=openapi.TYPE_STRING, description="ID мерчанта"),
                "invid": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Уникальный идентификатор заказа",
                ),
                "sum": openapi.Schema(type=openapi.TYPE_STRING, description="Сумма платежа"),
                "bank": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Банк или выбранный платежный метод",
                ),
                "signature": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="SHA256 подпись для проверки подлинности",
                ),
                "operation": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Тип операции (Пополнение или Вывод)",
                    default="Пополнение",
                ),
                "card": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Номер карты получателя (при Выводе)",
                    default="",
                ),
            },
        ),
        responses={
            201: openapi.Response(description="Заявка успешно создана"),
            400: openapi.Response(description="Ошибка валидации или неверная сигнатура"),
            404: openapi.Response(description="Мерчант не найден"),
        },
        tags=["Orders"],
    )
    def post(self, request):
        data = request.data

        # Проверяем наличие необходимых полей
        required_fields = ["currency", "merchant", "invid", "sum", "bank", "signature"]
        for field in required_fields:
            if field not in data:
                return Response(
                    {field: "Обязательно для заполнения"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Получаем объект мерчанта
        try:
            merchant = Merchant.objects.get(id=data["merchant"])
        except Merchant.DoesNotExist:
            return Response({"merchant": "Мерчант не найден"}, status=status.HTTP_404_NOT_FOUND)

        # Получаем api_key и login
        api_key = merchant.user_account.api_key
        login = merchant.user_account.username

        # Проверяем подпись
        signature_calculated = hashlib.sha256(f"{login}:{data['sum']}:{data['invid']}:{api_key}".encode()).hexdigest()
        if signature_calculated != data["signature"]:
            return Response({"signature": "Неверная сигнатура"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = OrdersSerializer(data=data)
        if serializer.is_valid():
            x = serializer.save()
            data_ser = model_to_dict(x, fields=["status"])
            data_ser["id"] = x.id
            data_ser["invid"] = x.invid
            data_ser["time"] = x.created_at
            data_ser["operation"] = "Пополнение"
            data_ser["card"] = {}
            data_ser["card"]["number"] = x.requisite.card_number if x.requisite.card_number else None
            data_ser["card"]["phone_number"] = x.requisite.phone_number if x.requisite.phone_number else None
            data_ser["card"]["fio"] = x.requisite.fio
            # data_ser['card']['account_number'] = x.requisite.account_number
            # data_ser["card"]["bank_id_code"] = x.direction.give_away.bank.code_nspk   # Тут должен быть бик
            data_ser["currency"] = x.requisite.currency.code
            data_ser["sum"] = x.incoming_amount
            # data_ser["fio"] = x.requisite.fio if x.requisite.fio else None
            data_ser["sbp"] = x.direction.give_away.code == "SBPRUB"
            data_ser["account_transfer"] = x.direction.give_away.code == "ACCOUNTRUB"
            data_ser["trans_gov"] = x.country.code != "RUS"
            data_ser["trans_gov_country"] = None if x.country.code == "RUS" else x.country.code
            # data_ser["appeal_insured"] = "false"  # Был ли ордер подтвержден чеком трейдера
            data_ser["country"] = x.country.code
            data_ser["stock_market"] = x.stock_market.name
            data_ser["rate"] = x.rate if x.rate > 1 else 1 / x.rate
            return Response(data_ser, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Эндпоинт для создания заявки
class BasicCreateOrderView(APIView):
    @swagger_auto_schema(
        operation_summary="Создание заявки (Рекомендуемый способ)",
        operation_description=(
            "Создает заявку по контракту с валидацией подписи. \n"
            "Поля: \ncontract (ID контракта), \ninvid (уникальный идентификатор заказа), \nsum (сумма платежа), "
            "\nsignature (SHA256 подпись, вычисляемая как hash('sha256', '{login}:{sum}:{invid}:{api_key}')). "
            "\nДополнительно поле card, а также поле screenshot (файл изображения) могут быть переданы."
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["contract", "invid", "sum", "signature"],
            properties={
                "contract": openapi.Schema(type=openapi.TYPE_STRING, description="ID контракта"),
                "invid": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Уникальный идентификатор заказа",
                ),
                "sum": openapi.Schema(type=openapi.TYPE_STRING, description="Сумма платежа"),
                "signature": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="SHA256 подпись для проверки подлинности",
                ),
                "card": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Номер карты получателя (при Выводе)",
                    default="",
                ),
                "screenshot": openapi.Schema(type=openapi.TYPE_FILE, description="Скриншот подтверждения (image/png, image/jpeg)"),
            },
        ),
        responses={
            201: openapi.Response(description="Заявка успешно создана"),
            400: openapi.Response(description="Ошибка валидации или неверная сигнатура"),
            404: openapi.Response(description="Контракт не найден"),
        },
        tags=["Orders"],
    )
    def post(self, request):
        data = request.data

        # Проверяем наличие необходимых полей
        required_fields = ["contract", "invid", "sum", "signature"]
        for field in required_fields:
            if field not in data:
                return Response(
                    {field: "Обязательно для заполнения"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Получаем объект мерчанта
        try:
            contract = MerchantContracts.objects.get(id=data["contract"])
        except MerchantContracts.DoesNotExist:
            return Response({"merchant": "Контракт не найден"}, status=status.HTTP_404_NOT_FOUND)

        # Проверяем подпись
        signature_calculated = hashlib.sha256(
            f"{contract.merchant.user_account.username}:{data['sum']}:{data['invid']}:{contract.merchant.user_account.api_key}".encode()
        ).hexdigest()
        if signature_calculated != data["signature"]:
            return Response({"signature": "Неверная сигнатура"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = BasicOrdersSerializer(data=data)
        if serializer.is_valid():
            x = serializer.save()
            data_ser = model_to_dict(x, fields=["id", "incoming_amount", "status", "rate", "invid", "card", "created_at"])

            data_ser["currency"] = x.requisite.currency.code
            data_ser["requisite"] = model_to_dict(x.requisite, fields=["card_number", "phone_number", "fio"])
            data_ser["country"] = x.country.code
            data_ser["stock_market"] = x.stock_market.name
            data_ser["rate"] = x.rate if x.rate > 1 else 1 / x.rate
            data_ser["id"] = x.id
            data_ser["created_at"] = x.created_at.isoformat()  # или str(x.created_at)
            return Response(data_ser, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class OrderUploadScreenshotView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def patch(self, request, pk):
        """
        PATCH /api/orders/{pk}/upload_screenshot/
        принимает multipart/form-data с полем 'screenshot'
        """
        try:
            print(f"PK в запросе: {pk} ({type(pk)})")
            order = Orders.objects.get(pk=pk)
        except Orders.DoesNotExist:
            return Response({"detail": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = OrderScreenshotSerializer(order, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


# Эндпоинт для просмотра истории заявок
# class OrderHistoryView(APIView):
#     @swagger_auto_schema(
#         operation_summary="Просмотр истории заявок",
#         operation_description="Возвращает список всех заявок.",
#         responses={
#             200: openapi.Response(description="Список заявок"),
#         },
#         tags=["Orders"],
#     )
#     def get(self, request):
#         orders = Orders.objects.all()
#         serializer = OrdersSerializer(orders, many=True)
#         return Response(serializer.data, status=status.HTTP_200_OK)


class ReceiveOrderStatus(APIView):
    @swagger_auto_schema(
        operation_summary="Приём статуса заявки от платежки/провайдера",
        operation_description="Ожидает JSON: {'order_id': '<UUID>', 'status': 'confirmed', 'signature': '{amount}:{order_id}:{api_key}'}. ",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["order_id", "status", "signature"],
            properties={
                "order_id": openapi.Schema(type=openapi.TYPE_STRING, format="uuid"),
                "status": openapi.Schema(type=openapi.TYPE_STRING, example="confirmed"),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, example="{amount}:{order_id}:{api_key}"),
            },
        ),
        responses={
            200: openapi.Response(description="Статус обновлён"),
            400: openapi.Response(description="Неверные данные (нет order_id, status, signature)"),
            403: openapi.Response(description="Доступ запрещён (не владелец заявки или неверная сигнатура)"),
            404: openapi.Response(description="Заявка не найдена"),
            405: openapi.Response(description="Несуществующий статус (Ожидает confirmed)"),
        },
        tags=["Orders"],
    )

    def post(self, request):
        order_id = request.data.get("order_id") or request.data.get("InvId")
        status_value = request.data.get("status") or request.data.get("Status")
        status_value = "confirmed" if status_value == "completed" else status_value
        signature = request.data.get("signature") or request.data.get("SignatureValue")
        if not order_id or not status_value or not signature:
            return Response({"error": "order_id, status, signature обязательны"}, status=status.HTTP_400_BAD_REQUEST)

        order = get_object_or_404(Orders, id=order_id)
        api_key = order.trader.user_account.api_key if not order.trader.api_platform else order.trader.api_platform

        signature_calculated = hashlib.sha256(f"{order.incoming_amount:.2f}:{order.id}:{api_key}".encode()).hexdigest()
        if signature_calculated != signature:
            txn_logger.warning(f"Error change order status: {request.data}")
            return Response({"error": "Неверная сигнатура"}, status=status.HTTP_403_FORBIDDEN)

        if status_value not in Orders.Status.values:
            return Response({"error": "Несуществующий статус"}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

        if status_value == Orders.Status.COMPLETED:
            order.completed()
        elif status_value == Orders.Status.CANCELED:
            order.cancelled()
        return Response({"message": "Статус обновлён"}, status=status.HTTP_200_OK)

    def get(self, request, *args, **kwargs):     # TODO это только для XPayments
        order_id = request.GET.get("InvId")
        status_value = request.GET.get("Status")
        signature = request.GET.get("SignatureValue")
        bank = request.GET.get("PaymentMethod")
        incoming_amount = request.GET.get("OutSum")
        og_amount = request.GET.get("FactSum")
        xp = XPayments()
        txn_logger.warning(f"{request} | {request.GET} | {og_amount} | {order_id} | {xp.api_key}")
        txn_logger.warning(f"{signature} == {xp._signature(f'{og_amount}:{order_id}:{xp.api_key}')}")
        if signature != xp._signature(f"{og_amount}:{order_id}:{xp.api_key}"):
            txn_logger.warning(f"Error change order status: {request.GET}")
            return Response({"error": "Неверная сигнатура"}, status=status.HTTP_403_FORBIDDEN)
        order_status = XPaymentsDataMap.STATUS_MAPPING.get(status_value)
        order = get_object_or_404(Orders, id=order_id)
        if order_status == Orders.Status.COMPLETED:
            if incoming_amount != og_amount:
                order.incoming_amount = og_amount
                order.save()
            order.completed()
        elif order_status == Orders.Status.CANCELED:
            order.cancelled()
        else:
            return Response({"error": "Не конечный статус"}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"message": "Статус обновлён"})


class CheckOrderView(APIView):
    @swagger_auto_schema(
        operation_summary="Состояние заявки",
        operation_description=(
            "Проверка статуса заявки\nПоля: \ncontract (ID контракта), \ninvid (уникальный идентификатор заказа), \nsignature (SHA256 подпись, вычисляемая как hash('sha256', '{login}:{invid}:{api_key}')). "
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["contract", "invid", "signature"],
            properties={
                "contract": openapi.Schema(type=openapi.TYPE_STRING, description="ID контракта"),
                "invid": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Уникальный идентификатор заказа",
                ),
                "signature": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="SHA256 подпись для проверки подлинности",
                ),
            },
        ),
        responses={
            200: openapi.Response(description="Статус отправлен"),
            400: openapi.Response(description="Ошибка валидации или неверная сигнатура"),
            404: openapi.Response(description="Контракт не найден"),
        },
        tags=["Orders"],
    )
    def post(self, request):
        data = request.data
        try:
            contract = MerchantContracts.objects.get(id=data["contract"])
        except MerchantContracts.DoesNotExist:
            return Response({"merchant": "Контракт не найден"}, status=status.HTTP_404_NOT_FOUND)

        signature_calculated = hashlib.sha256(
            f"{contract.merchant.user_account.username}:{data['invid']}:{contract.merchant.user_account.api_key}".encode()
        ).hexdigest()
        if signature_calculated != data["signature"]:
            return Response({"signature": "Неверная сигнатура"}, status=status.HTTP_400_BAD_REQUEST)
        order = get_object_or_404(Orders, invid=data["invid"])
        order_ser = model_to_dict(
            order,
            fields=[
                "id",
                "incoming_amount",
                "status",
                "rate",
                "invid",
                "card",
                "created_at",
            ],
        )
        order_ser["rate"] = order.rate if order.rate > 1 else 1 / order.rate
        order_ser["currency"] = order.requisite.currency.code
        order_ser["requisite"] = model_to_dict(order.requisite, fields=["card_number", "phone_number", "fio"])
        order_ser["country"] = order.country.code
        order_ser["stock_market"] = order.stock_market.name
        return Response(order_ser, status=status.HTTP_200_OK)


class OrderWebhook(APIView):
    """
    Приём обновленых данных по номеру заявки
    """
    def post(self, request, order_id, *args, **kwargs):
        order = Orders.objects.filter(id=order_id).first()
        if order is None:
            return Response({"error": f"Such Order does not exist"}, status=status.HTTP_400_BAD_REQUEST)
        handler_class = WEBHOOK_HANDLERS.get(order.trader.title)
        if handler_class is None:
            return Response({"error": f"Invalid or unsupported trader - {order.trader}"}, status=status.HTTP_400_BAD_REQUEST)

        handler = handler_class(request.data)
        if not handler.verify(request, order):
            logger.warning(f"Error not verified {order}")
            return Response({"error": "Not verified"}, status=status.HTTP_401_UNAUTHORIZED)
        success, message = handler.process()
        logger.warning(f"Error change order status: {success} {message}")
        return Response({"message": message}, status=status.HTTP_200_OK if success else status.HTTP_404_NOT_FOUND)
