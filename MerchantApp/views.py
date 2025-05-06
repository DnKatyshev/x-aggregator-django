from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, Http404
from django.shortcuts import render, get_object_or_404
from collections import OrderedDict

from .models import Merchant, MerchantContracts

def main_view(request):
    """
    Представление для главной страницы сайта.
    Рендерит шаблон templates/main/main_site.html
    и возвращает его в ответ на GET-запрос.
    """
    context = {
        'title': 'Главная',  
    }
    # Отдаём шаблон, внутри которого будет жить React
    return render(request, 'main/main_site.html', context)

@login_required
def available_contracts(request):
    """
    Возвращает JSON в виде списка направлений у текущего мерчанта,
    внутри каждого направления — данных give_away и привязанного к нему банка.
    """
    try:
        merchant = request.user.merchant.get(is_active=True)
    except Merchant.DoesNotExist:
        raise Http404("Активный мерчант не найден для текущего пользователя.")

    # Выбираем все контракты вместе с вложенными direction → give_away → bank
    contracts = (
        MerchantContracts.objects
        .filter(merchant=merchant)
        .select_related(
            'direction',
            'direction__give_away',
            'direction__give_away__bank'
        )
    )

    # Сгруппируем по направлению (одно направление может быть в нескольких контрактах,
    # но для вас, возможно, достаточно уникальных направлений)
    grouped = OrderedDict()
    for c in contracts:
        d = c.direction
        key = str(d.id)
        if key not in grouped:
            grouped[key] = {
                'direction_id': key,
                'symbol': d.symbol.symbol,                # например, “BTCUSDT”
                'give_away': {
                    'id': d.give_away.id,
                    'name': d.give_away.name,
                    'code': d.give_away.code,
                    'bank': {
                        'id': d.give_away.bank.id if d.give_away.bank else None,
                        'name': d.give_away.bank.name if d.give_away.bank else None,
                    }
                },
                # если нужны receive и другие поля — можно добавить
                'contracts': []
            }

        # При необходимости в каждой группе можно добавить детали контракта
        grouped[key]['contracts'].append({
            'contract_id': str(c.id),
            'fee': c.fee,
            'min_amount': c.min_amount,
            'max_amount': c.max_amount,
            'sla': c.sla,
            'lifetime_order': c.lifetime_order,
        })

    # Преобразуем OrderedDict в список
    data = list(grouped.values())

    return JsonResponse({'directions': data}, safe=False)