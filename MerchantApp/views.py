from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden
from collections import OrderedDict

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Merchant, MerchantContracts
from .serializer import MerchantSerializer 


def main_view(request):
    """
    Представление для главной страницы сайта.
    Рендерит шаблон templates/main/main_site.html
    и возвращает его в ответ на GET-запрос.
    """
    print("▶️ main_view() hit!")
    return render(request, 'main/main_site.html', {'title': 'Главная'})


class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API для работы с мерчантами.
    Поддерживает методы:
      - list:   GET /merchant/            (список активных мерчантов)
      - retrieve: GET /merchant/{pk}/     (информация по одному мерчанту)
      - contracts: GET /merchant/{pk}/contracts/ (доступные контракты)
    """
    queryset = Merchant.objects.filter(is_active=True)
    serializer_class = MerchantSerializer

    @action(detail=True, methods=['get'], url_path='contracts')
    def available_contracts(self, request, pk=None):
        # pk уже содержит merchant_id из URL
        merchant_id = pk
        if not merchant_id:
            return HttpResponseForbidden("Invalid merchant_id")

        try:
            merchant = Merchant.objects.get(pk=merchant_id)
        except Merchant.DoesNotExist:
            print(f"Merchant with id {merchant_id} not found")
            return JsonResponse({'error': 'Merchant not found'}, status=404)

        # достаём активные контракты
        contracts_qs = (
            MerchantContracts.objects
            .filter(merchant=merchant)
            .select_related(
                'direction',
                'direction__give_away',
                'direction__give_away__bank'
            )
        )
        print("contracts_qs: ", contracts_qs)
        grouped = OrderedDict()
        for c in contracts_qs:
            d = c.direction
            key = str(d.id)
            print("c.id: ", c.id)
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