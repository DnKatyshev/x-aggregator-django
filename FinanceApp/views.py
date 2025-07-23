import base64
import hashlib
import io
import json
import logging
import random
import traceback

import qrcode
from django.forms import model_to_dict
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status

from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from MerchantApp.models import Merchant, MerchantContracts
from TraderApp.integrations import ORDER_DATA

from .models import Deposit, Orders, Trader
from .serializers import BasicOrdersSerializer, OrderScreenshotSerializer, OrdersSerializer
from .tasks import check_deposit_task
from .webhook import WEBHOOK_HANDLERS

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
            "\ninvid (уникальный идентификатор заказа), \nsum (сумма платежа), \nway (выбранный платежный метод), "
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
                "way": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Выбранный платежный метод",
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
        required_fields = ["currency", "merchant", "invid", "sum", "signature"]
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
            data_ser = model_to_dict(x, fields=["invid", "incoming_amount", "og_amount", "status"])
            field_req = ["fio", "card_number", "phone_number"]
            # field_req.append("bank_account")
            data_ser["requisite"] = model_to_dict(x.requisite, fields=field_req)
            data_ser["currency"] = x.requisite.currency.code
            data_ser["way"] = x.way.code
            data_ser["country"] = x.country.code
            data_ser["stock_market"] = x.stock_market.name
            data_ser["rate"] = x.rate if x.rate > 1 else 1 / x.rate
            data_ser["id"] = x.id
            data_ser["created_at"] = x.created_at.isoformat()
            data_ser["ttl"] = max(int((x.merchant_deadline * 60) - (x.created_at - timezone.now()).total_seconds()), 0)
            return Response(data_ser, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Эндпоинт для создания заявки
class BasicCreateOrderView(APIView):
    @swagger_auto_schema(
        operation_summary="Создание заявки (Рекомендуемый способ)",
        operation_description=(
            "Создаёт заявку по контракту с валидацией подписи.\n"
            "Поля в теле запроса:\n"
            "- contract (ID контракта)\n"
            "- invid (уникальный идентификатор заказа)\n"
            "- sum (сумма платежа)\n"
            "- signature (SHA256 подпись, hash('sha256', '{login}:{sum}:{invid}:{api_key}'))\n"
            "- way (код и название способа перевода)\n"
            "    • По номеру карты — `card`\n"
            "    • Система быстрых платежей (СБП) — `sbp`\n"
            "    • На банковский счёт — `bank_account`\n"
            "- card (необязательно, номер карты получателя при выводе)\n"
        ),
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=[
                "contract",
                "invid",
                "sum",
                "signature",
            ],
            properties={
                "contract": openapi.Schema(type=openapi.TYPE_STRING, description="ID контракта"),
                "invid": openapi.Schema(type=openapi.TYPE_STRING, description="Уникальный идентификатор заказа"),
                "sum": openapi.Schema(type=openapi.TYPE_STRING, description="Сумма платежа"),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, description="SHA256 подпись для проверки подлинности"),
                "way": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description=(
                        "Код метода перевода. Возможные значения:\n"
                        "• По номеру карты — `card`\n"
                        "• Система быстрых платежей (СБП) — `sbp`\n"
                        "• На банковский счёт — `bank_account`"
                    ),
                    enum=["card", "sbp", "bank_account"],
                    example="card",
                ),
                "card": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Номер карты получателя (при выводе)",
                    default="",
                ),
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
                logger.error(f"Missing field in request: {field}")
                return Response(
                    {field: "Обязательно для заполнения"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Получаем объект мерчанта
        try:
            contract = MerchantContracts.objects.get(id=data["contract"])
        except MerchantContracts.DoesNotExist:
            logger.error(f"Contract not found: {data.get('contract')}")
            return Response({"merchant": "Контракт не найден"}, status=status.HTTP_404_NOT_FOUND)

        # Проверяем подпись
        signature_calculated = hashlib.sha256(
            f"{contract.merchant.user_account.username}:{data['sum']}:{data['invid']}:{contract.merchant.user_account.api_key}".encode()
        ).hexdigest()
        if signature_calculated != data["signature"]:
            logger.error(f"Invalid signature. Calculated={signature_calculated}, Received={data['signature']}")
            return Response({"signature": "Неверная сигнатура"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = BasicOrdersSerializer(data=data)
        if serializer.is_valid():
            x = serializer.save()
            data_ser = model_to_dict(x, fields=["incoming_amount", "og_amount", "status", "rate", "invid"])
            data_ser["currency"] = x.requisite.currency.code
            field_req = ["fio", "card_number", "phone_number"]
            # field_req.append("bank_account")
            data_ser["requisite"] = model_to_dict(x.requisite, fields=field_req)
            data_ser["way"] = x.way.code
            data_ser["country"] = x.country.code
            data_ser["stock_market"] = x.stock_market.name
            data_ser["rate"] = x.rate if x.rate > 1 else 1 / x.rate
            data_ser["id"] = x.id
            data_ser["created_at"] = x.created_at.isoformat()
            data_ser["ttl"] = max(int((x.merchant_deadline * 60) - (x.created_at - timezone.now()).total_seconds()), 0)
            return Response(data_ser, status=status.HTTP_201_CREATED)
        logger.error(traceback.format_exc())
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
            405: openapi.Response(description="Несуществующий статус"),
        },
        tags=["Orders"],
    )
    def post(self, request):
        order_id = request.data.get("order_id") or request.data.get("InvId")
        status_value = request.data.get("status") or request.data.get("Status")
        signature = request.data.get("signature") or request.data.get("SignatureValue")
        if not order_id or not status_value or not signature:
            logger.warning(f"Error data: {request.data}, {request.headers}")
            return Response({"error": "order_id, status, signature обязательны"}, status=status.HTTP_400_BAD_REQUEST)
        order = get_object_or_404(Orders, id=order_id)
        trader_hendler = ORDER_DATA.get(order.trader.title)  # TODO продумать унификацию под любые платежки
        trader_data = trader_hendler(request.data, new=False)
        api_key = order.trader.user_account.api_key if not order.trader.api_platform else order.trader.api_platform
        in_amount = trader_data.incoming_amount()
        signature_calculated = hashlib.sha256(f"{in_amount}:{order.id}:{api_key}".encode()).hexdigest()
        if signature_calculated != signature:
            txn_logger.warning(f"Error change order status: {request.data}")
            return Response({"error": "Неверная сигнатура"}, status=status.HTTP_403_FORBIDDEN)
        tr_status = trader_data.status()
        if tr_status not in Orders.Status.values:
            logger.warning(f"Error status: {tr_status} - {request.data}")
            return Response({"error": "Несуществующий статус"}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        match tr_status:
            case Orders.Status.COMPLETED:
                if order.status != Orders.Status.COMPLETED:
                    order.completed()
            case Orders.Status.CANCELED:
                if order.status not in [Orders.Status.CANCELED, Orders.Status.COMPLETED]:
                    order.canceled()
        txn_logger.info(f"message: От {order.trader.title} по заявке {trader_data.id()} получен статус {tr_status}")
        return Response({"message": "Статус обновлён"}, status=status.HTTP_200_OK)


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
        order = Orders.objects.filter(invid=data["invid"]).first()
        if not order:
            return Response({"order": "Заказ не найден"}, status=status.HTTP_404_NOT_FOUND)
        order_ser = model_to_dict(
            order,
            fields=[
                "id",
                "incoming_amount",
                "og_amount",
                "status",
                "rate",
                "invid",
                "created_at",
            ],
        )
        order_ser["rate"] = order.rate if order.rate > 1 else 1 / order.rate
        order_ser["currency"] = order.requisite.currency.code
        field_req = ["fio"]
        if order.way.code == "card":
            field_req.append("card_number")
        elif order.way.code == "sbp":
            field_req.append("phone_number")
        elif order.way.code == "bank_account":
            field_req.append("bank_account")
        order_ser["requisite"] = model_to_dict(order.requisite, fields=field_req)
        order_ser["way"] = order.way.code
        order_ser["country"] = order.country.code
        order_ser["stock_market"] = order.stock_market.name
        order_ser["id"] = order.id
        order_ser["created_at"] = order.created_at.isoformat()
        order_ser["ttl"] = max(int((order.merchant_deadline * 60) - (order.created_at - timezone.now()).total_seconds()), 0)
        return Response(order_ser, status=status.HTTP_200_OK)


class OrderWebhook(APIView):
    """
    Приём обновленных данных по номеру заявки
    """

    def post(self, request, order_id, *args, **kwargs):
        order = Orders.objects.filter(id=order_id).first()
        if order is None:
            return Response({"error": "Such Order does not exist"}, status=status.HTTP_400_BAD_REQUEST)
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


class Webhook(APIView):
    """
    Приём обновленных данных по платежке
    """

    def post(self, request, trader, *args, **kwargs):
        order_handler = ORDER_DATA.get(trader, "")
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = x_forwarded_for.split(",")[0]
        if not order_handler:
            return Response({"error": "Не известная платежка"}, status=status.HTTP_404_NOT_FOUND)
        request_data = request.data
        request_data["headers"] = request.headers
        if request.headers.get("X-Signature"):  # Эту часть можно убрать, как поправим в интеграциях
            request_data["signature"] = request.headers.get("X-Signature")
        order_data = order_handler(request_data, new=False)
        if not order_data.validate_signature():
            logger.warning(f"Error: [{trader}] not verified")
            return Response({"error": "Неверная подпись"}, status=status.HTTP_401_UNAUTHORIZED)
        if not order_data.validate_ip(ip):
            logger.warning(f"Error: [{ip}] not verified")
            return Response({"error": "Неверный ip запроса"}, status=status.HTTP_400_BAD_REQUEST)
        order = Orders.objects.filter(id=order_data.id()).first()
        if not order:
            logger.warning(f"Error: [{trader}] Заказ не найден {order_data.id()}")
            return Response({"error": "Заказ не найден"}, status=status.HTTP_404_NOT_FOUND)
        match order_data.status():
            case Orders.Status.COMPLETED:
                if order.status != Orders.Status.COMPLETED:
                    order.completed()
                    txn_logger.info(f"Update order: [{trader}] {order_data.id()} - {Orders.Status.COMPLETED}")
                else:
                    logger.info(f"Update order: [{trader}] статус уже был {order_data.status()}")
            case Orders.Status.CANCELED:
                if order.status not in [Orders.Status.CANCELED, Orders.Status.COMPLETED]:
                    order.canceled()
                    txn_logger.info(f"Update order: [{trader}] {order_data.id()} - {Orders.Status.CANCELED}")
                else:
                    logger.info(f"Update order: [{trader}] статус уже был {order_data.status()}")
            case _:
                logger.warning(f"Warning: [{trader}] Не конечный статус {order_data.status()}")
                return Response({"Warning": "Не конечный статус"}, status=status.HTTP_200_OK)
        return Response({"status": "ok"}, status=status.HTTP_202_ACCEPTED)
