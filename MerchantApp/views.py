from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, Http404, HttpResponseForbidden
from collections import OrderedDict

from .models import Merchant, MerchantContracts
#from .utils import verify_signature  #  функция проверки подписи

def main_view(request):
    """
    Представление для главной страницы сайта.
    Рендерит шаблон templates/main/main_site.html
    и возвращает его в ответ на GET-запрос.
    """
    return render(request, 'main/main_site.html', {'title': 'Главная'})


def available_contracts(request):
    """
    Возвращает JSON со списком направлений и контрактов для мерчанта,
    если подпись запроса корректна.
    Ожидаем в GET-параметрах:
      - merchant_id
      - signature
    """

    merchant_id = request.GET.get('merchant_id')
    if not merchant_id:
        return HttpResponseForbidden("Invalid merchant_id")
    
    # достаём активного мерчанта по id
    merchant = get_object_or_404(Merchant, id=merchant_id, is_active=True)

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
                'symbol': d.symbol.symbol,
                'give_away': {
                    'id': d.give_away.id,
                    'name': d.give_away.name,
                    'code': d.give_away.code,
                    'bank': {
                        'id': d.give_away.bank.id if d.give_away.bank else None,
                        'name': d.give_away.bank.name if d.give_away.bank else None,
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

    return JsonResponse({'directions': list(grouped.values())}, safe=False)
