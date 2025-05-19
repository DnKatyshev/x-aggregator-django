from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status, permissions, viewsets
from rest_framework.validators import ValidationError
from .models import Appeal, File
from .serializers import AppealSerializer, AppealStatusSerializer, FileSerializer
from django.core.files.uploadedfile import InMemoryUploadedFile
from FinanceApp.models import Orders
from .signatures import get_create_appeal_signature, get_check_status_signature, get_receive_status_signature, get_add_file_signature
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from MerchantApp.models import Merchant
from TraderApp.models import Trader
from django.db.models import Q


class AppealsViewset(viewsets.ViewSet):
    lookup_field = "id"

    @swagger_auto_schema(
        operation_description="""
        Create new Appeal
        signature formula:
        apikey:order_id:sum
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "order_id": openapi.Schema(type=openapi.TYPE_STRING, description="Order ID"),
                "sum": openapi.Schema(type=openapi.TYPE_INTEGER, description="sum of appeal"),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, description="signature for validation"),
                "merchant": openapi.Schema(type=openapi.TYPE_STRING, description="merchant"),
                "is_repeat_payment": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="appeal for second payment to old requisites"),
            },
        ),
        responses={201: AppealSerializer, 400: "Bad Request"},
    )
    def create(self, request):
        """
        signature formula:
        apikey:order_id:sum
        """
        order_id = request.data.get("order_id")
        order = Orders.objects.filter(id=order_id).first()
        if order is None:
            return Response({"error": "There is no such order."}, status=status.HTTP_400_BAD_REQUEST)
        merchant_id = request.data.get("merchant")
        if merchant_id is None:
            raise ValidationError("no merchant_id in your request")
        merchant = Merchant.objects.filter(id=merchant_id).first()
        if merchant is None:
            raise ValidationError("Such merchant doesnt exist")

        if Appeal.objects.filter(order_id=order_id, status=Appeal.Status.PENDING).exists():
            return Response({"error": "There is already a pending appeal for this order."}, status=status.HTTP_400_BAD_REQUEST)

        if get_create_appeal_signature(merchant.user_account.api_key, order_id, request.data.get("sum")) != request.data.get("signature"):
            return Response({"error": "wrong signature"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = AppealSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=merchant.user_account, order=order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        operation_description="""
        Get status of appeal
        signature formula:
        apikey:order_id:appeal_id 
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "appeal_id": openapi.Schema(type=openapi.TYPE_STRING, description="appeal_id"),
                "merchant": openapi.Schema(type=openapi.TYPE_STRING, description="merchant"),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, description="signature"),
            },
        ),
        responses={200: AppealStatusSerializer, 404: "Not Found", 400: "Bad Request"},
    )
    @action(detail=False, methods=["post"], url_path="check-status")
    def check_status(self, request):
        """
        signature formula:
        apikey:order_id:appeal_id
        """
        appeal_id = request.data.get("appeal_id")
        merchant_id = request.data.get("merchant")
        if appeal_id is None:
            raise ValidationError("no appeal_id in your request")
        if merchant_id is None:
            raise ValidationError("no merchant_id in your request")

        appeal = Appeal.objects.filter(id=appeal_id).first()
        if appeal is None:
            raise ValidationError("Such appeal doesnt exist")
        merchant = Merchant.objects.filter(id=merchant_id).first()
        if merchant is None:
            raise ValidationError("Such merchant doesnt exist")

        orders = Orders.objects.filter(Q(merchant__user_account=merchant.user_account) | Q(trader__user_account=merchant.user_account))
        if appeal.order not in orders:
            raise ValidationError("you dont have access to this appeal")
        if get_check_status_signature(merchant.user_account.api_key, appeal.order.id, appeal.id) != request.data.get("signature"):
            raise ValidationError("wrong signature")

        appeal_serializer = AppealStatusSerializer(appeal).data
        return Response(appeal_serializer, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="""
        Change status of appeal
        signature formula:
        apikey:order_id:appeal_id 
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "appeal_id": openapi.Schema(type=openapi.TYPE_STRING, description="appeal_id"),
                "trader": openapi.Schema(type=openapi.TYPE_STRING, description="merchant"),
                "status": openapi.Schema(type=openapi.TYPE_STRING, description="status of appeal"),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, description="signature"),
            },
        ),
        responses={200: AppealStatusSerializer, 404: "Not Found", 400: "Bad Request"},
    )
    @action(detail=False, methods=["post"], url_path="receive-status")
    def receive_status(self, request):
        """
        signature formula:
        apikey:order_id:appeal_id
        """
        appeal_id = request.data.get("appeal_id")
        trader_id = request.data.get("trader")
        status = request.data.get("status")
        if appeal_id is None:
            raise ValidationError("no appeal_id in your request")
        if trader_id is None:
            raise ValidationError("no trader_id in your request")
        print(Appeal.Status.values)
        if status is None or (status not in Appeal.Status.values):
            raise ValidationError("no status in your request or status is invalid")

        appeal = Appeal.objects.filter(id=appeal_id).first()
        if appeal is None:
            raise ValidationError("Such appeal doesnt exist")
        trader = Trader.objects.filter(id=trader_id).first()
        if trader is None:
            raise ValidationError("Such trader doesnt exist")

        orders = Orders.objects.filter(Q(merchant__user_account=trader.user_account) | Q(trader__user_account=trader.user_account))
        if appeal.order not in orders:
            raise ValidationError("you dont have access to this appeal")
        if get_receive_status_signature(trader.user_account.api_key, appeal.order.id, appeal.id) != request.data.get("signature"):
            raise ValidationError("wrong signature")

        appeal.status = status
        appeal.save()
        return Response({"status": status, "id": appeal_id}, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="""
        Add file to existing appeal
        Signature formula:
        apikey:order_id:appeal_id 
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "file": openapi.Schema(type=openapi.TYPE_FILE, description="file you want to upload"),
                "type": openapi.Schema(type=openapi.TYPE_STRING, description="type of file - check|extract|video"),
                "category": openapi.Schema(type=openapi.TYPE_STRING, description="category of file - photo|screenshot|file|video"),
                "side": openapi.Schema(type=openapi.TYPE_STRING, description="side of appeal - merchant|trader "),
                "signature": openapi.Schema(type=openapi.TYPE_STRING, description="signature"),
                "appeal_id": openapi.Schema(type=openapi.TYPE_STRING, description="appeal_id"),
                "merchant": openapi.Schema(type=openapi.TYPE_STRING, description="merchant"),
            },
        ),
        responses={201: "File successfully added", 400: "Bad Request"},
    )
    @action(detail=False, methods=["post"], url_path="add_file")
    def add_file(self, request, id=None):
        """
        signature formula:
        apikey:order_id:appeal_id

        """
        appeal_id = request.data.get("appeal_id")
        merchant_id = request.data.get("merchant")
        if appeal_id is None:
            raise ValidationError("no appeal_id in your request")
        if merchant_id is None:
            raise ValidationError("no merchant_id in your request")

        appeal = Appeal.objects.filter(id=appeal_id).first()
        if appeal is None:
            raise ValidationError("Such appeal doesnt exist")
        merchant = Merchant.objects.filter(id=merchant_id).first()
        if merchant is None:
            raise ValidationError("Such merchant doesnt exist")

        # проверка прав пользователя
        orders = Orders.objects.filter(Q(merchant__user_account=merchant.user_account) | Q(trader__user_account=merchant.user_account))
        if appeal.order not in orders:
            raise ValidationError("you dont have access to this appeal")
        if get_add_file_signature(merchant.user_account.api_key, appeal.order.id, appeal.id) != request.data.get("signature"):
            raise ValidationError("wrong signature")

        # проверяем статус апилки
        if appeal.status != Appeal.Status.PENDING:
            raise ValidationError("Files can only be added to pending appeals")

        if "file" not in request.FILES:
            raise ValidationError("No file was provided")

        file_data = request.FILES["file"]
        if not isinstance(file_data, InMemoryUploadedFile):
            raise ValidationError("Invalid file format")

        file_serializer = FileSerializer(data=request.data, context={"request": request})
        file_serializer.is_valid(raise_exception=True)

        try:
            new_file = File.objects.create(
                file=request.FILES["file"],
                type=file_serializer.validated_data.get("type"),
                category=file_serializer.validated_data.get("category"),
                side=file_serializer.validated_data.get("side"),
            )

            appeal.files.add(new_file)
            return Response({"message": "Файл успешно добавлен", "file": file_serializer.data}, status=status.HTTP_201_CREATED)
        except Exception as e:
            raise ValidationError(f"Ошибка при создании файла: {str(e)}")
