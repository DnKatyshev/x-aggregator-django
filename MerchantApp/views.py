# MerchantApp/views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.decorators import action
from collections import OrderedDict
import hashlib
import requests

from .models import Merchant, MerchantContracts
from .serializer import MerchantSerializer


def main_view(request):
    """
    Рендерит шаблон main_site.html с React.
    """
    return render(request, 'main/main_site.html', {'title': 'Главная'})


class VerifyPaymentView(APIView):
    """
    Принимает POST JSON:
      {
        "invid":      "<order id>",
        "sum":        "<amount>",
        "merchant_id":"<merchant UUID>",
        "signature":  "<sha256hex>"
      }
    Считает:
      sha256(f"{sum}:{invid}:{api_key}:{merchant_id}")
    и сравнивает.
    """
    def post(self, request):
        data = request.data
        invid       = data.get('invid')
        sum_        = data.get('sum')
        merchant_id = data.get('merchant_id')
        sig         = data.get('signature')

        # 1) Проверяем, что всё есть
        if not all([invid, sum_, merchant_id, sig]):
            return Response({"detail": "Missing params"}, status=status.HTTP_400_BAD_REQUEST)

        # 2) Достаём merchant и api_key
        merchant = get_object_or_404(Merchant, pk=merchant_id)
        api_key  = merchant.user_account.api_key

        # 3) Пересчитываем sha256
        raw = f"{sum_}:{invid}:{api_key}:{merchant_id}"
        signature_calculated = hashlib.sha256(raw.encode()).hexdigest()

        # 4) Сравниваем
        if signature_calculated != sig:
            return Response({"signature": "Неверная сигнатура"}, status=status.HTTP_400_BAD_REQUEST)

        # 5) Если всё ок — редиректим браузер на React-флоу с нужными GET-параметрами
        redirect_url = f"https://your-domain.com/merchant/?invid={invid}&sum={sum_}&merchant_id={merchant_id}"
        return redirect(redirect_url)  # это отдаст HTTP 302 с Location


class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Остальной ваш ViewSet без изменений:
    GET /merchant/, GET /merchant/{pk}/, GET /merchant/{pk}/contracts/
    """
    queryset = Merchant.objects.filter(is_active=True)
    serializer_class = MerchantSerializer

    @action(detail=True, methods=['get'], url_path='contracts')
    def available_contracts(self, request, pk=None):
        merchant = get_object_or_404(Merchant, pk=pk)
        contracts_qs = (
            MerchantContracts.objects
            .filter(merchant=merchant)
            .select_related(
                'direction',
                'direction__give_away',
                'direction__give_away__bank'
            )
        )
        grouped = OrderedDict()
        for c in contracts_qs:
            d = c.direction
            key = str(d.id)
            if key not in grouped:
                grouped[key] = {
                    'direction_id': key,
                    'symbol': d.symbol.code,
                    'give_away': {
                        'id': d.give_away.id,
                        'name': d.give_away.name,
                        'code': d.give_away.code,
                        'bank': {
                            'id': d.give_away.bank.id if d.give_away.bank else None,
                            'name': d.give_away.bank.name if d.give_away.bank else None,
                            'logo': d.give_away.bank.logo.url if d.give_away.bank.logo else None,
                        }
                    },
                    'contracts': []
                }
            grouped[key]['contracts'].append({
                'contract_id': str(c.id),
                'fee': c.fee,
                'min_amount': c.min_amount,
                'max_amount': c.max_amount,
                'sla': c.sla,
                'lifetime_order': c.lifetime_order,
            })

        return Response({'directions': list(grouped.values())})

class SubmitCreateOrderView(APIView):
    """
    Принимает от клиента JSON:
      {
        "contract_id": "...",
        "invid":       "...",
        "sum":         "..."
      }
    На сервере:
      1) Достаём contract -> merchant -> api_key
      2) Считаем signature = sha256(f"{sum}:{invid}:{api_key}:{merchant_id}")
      3) Собираем payload для внутреннего /api/order/
      4) POST /api/order/ и возвращаем клиенту его ответ
    """
    def post(self, request):
        data = request.data
        contract_id = data.get('contract_id')
        invid       = data.get('invid')
        sum_        = data.get('sum')

        # 1) Проверяем, что все поля есть
        if not all([contract_id, invid, sum_]):
            return Response(
                {"detail": "Missing contract_id, invid or sum"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2) Находим контракт и merchant
        contract = get_object_or_404(MerchantContracts, pk=contract_id)
        merchant = contract.merchant
        merchant_id = str(merchant.id)
        api_key = merchant.user_account.api_key 
        login  = merchant.user_account.username

        # 3) Генерируем подпись
        raw = f"{login}:{sum_}:{invid}:{api_key}"

        signature = hashlib.sha256(raw.encode()).hexdigest()

        # 4) Формируем тело запроса к внутреннему API
        internal_payload = {
            "contract":  contract_id,
            "invid":     invid,
            "sum":       sum_,
            "signature": signature
        }

        # 5) Отправляем запрос во внутренний /api/order/
        #    Предполагается, что DRF-приложение доступно по тому же домену
        url = request.build_absolute_uri("/api/order/")
        headers = {
            "Content-Type": "application/json",
            # если есть внутренняя авторизация, добавьте её, например:
            # "Authorization": f"Bearer {settings.INTERNAL_API_TOKEN}"
        }
        resp = requests.post(url, json=internal_payload, headers=headers)

        # 6) Пробрасываем результат клиенту
        if resp.status_code not in (200, 201):
            return Response(
                {"detail": "Error creating order", "errors": resp.json()},
                status=status.HTTP_502_BAD_GATEWAY
            )

        return Response(resp, status=resp.status_code)