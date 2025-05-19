from drf_yasg.utils import swagger_auto_schema
from rest_framework import viewsets

from MainApp.models import Currencies
from MainApp.serializers import CurrencySerializer


class CurrencyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Currencies.objects.select_related("asset", "bank").all()
    serializer_class = CurrencySerializer

    @swagger_auto_schema(
        operation_summary="Список валют",
        operation_description="Возвращает список всех валют в системе, каждая запись содержит вложенные объекты `asset` и `bank`.",
        responses={200: CurrencySerializer(many=True)},
        tags=["Currencies"],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_summary="Детали валюты",
        operation_description="Возвращает детальную информацию по валюте с указанным `id`.",
        responses={200: CurrencySerializer(), 404: "Not Found"},
        tags=["Currencies"],
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)
