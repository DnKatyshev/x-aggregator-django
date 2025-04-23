from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status, permissions, viewsets
from rest_framework.validators import ValidationError
from .models import Appeal, File
from .serializers import AppealSerializer, AppealStatusSerializer, FileSerializer
from django.core.files.uploadedfile import InMemoryUploadedFile
from FinanceApp.models import Orders


class AppealApiView(viewsets.ModelViewSet):
    serializer_class = AppealSerializer
    queryset = Appeal.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "id"

    def get_queryset(self):
        queryset = Appeal.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(user=self.request.user)
        return queryset

    def perform_create(self, serializer):
        request = self.request
        if not (request.user.groups.filter(name="Мерчант").exists() or request.user.is_staff):
            raise ValidationError("You must be a merchant to create appeals")
        
        order_id = request.data.get("order")
        try:
            order = Orders.objects.get(id=order_id)
        except Orders.DoesNotExist:
            raise ValidationError("Order not found")
        
        serializer.save(user=request.user, order=order)

    @action(detail=True, methods=["get"])
    def check_status(self, request, id=None):
        appeal = self.get_object()
        if appeal is None:
            raise ValidationError("Such appeal doesnt exist")

        if not (request.user.groups.filter(name="Мерчант").exists() or request.user.groups.filter(name="Трейдер").exists()):
            raise ValidationError("Only merchants and traders can check appeal status")

        appeal_serializer = AppealStatusSerializer(appeal).data
        return Response(appeal_serializer, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def add_file(self, request, id=None):
        """
        прикрепить файл к существующей аппеляции
        ожидаемый POST запрос:
        {
            "file": <binary_file_data>,
            "type": "check|extract|video",
            "category": "photo|screenshot|file|video",
            "side": "merchant|trader"
        }
        """
        appeal = self.get_object()

        # проверка прав пользователя
        if not (request.user.groups.filter(name="Мерчант").exists() or request.user.groups.filter(name="Трейдер").exists()):
            raise ValidationError("Only merchants and traders can add files to appeals")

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
