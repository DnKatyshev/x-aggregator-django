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

import logging

logger = logging.getLogger(__name__)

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
        redirect_url = f"http://127.0.0.1:8000/merchant/?invid={invid}&sum={sum_}&merchant_id={merchant_id}"
        return Response({
                "invid": invid,
                "sum": sum_,
                "merchant_id": merchant_id,
                "redirect_url": redirect_url
            }, status=200)


# class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
#     """
#     Остальной ваш ViewSet без изменений:
#     GET /merchant/, GET /merchant/{pk}/, GET /merchant/{pk}/contracts/
#     """
#     queryset = Merchant.objects.filter(is_active=True)
#     serializer_class = MerchantSerializer

#     @action(detail=True, methods=['get'], url_path='contracts')
#     def available_contracts(self, request, pk=None):
#         merchant = get_object_or_404(Merchant, pk=pk)
#         contracts_qs = (
#             MerchantContracts.objects
#             .filter(merchant=merchant)
#             .select_related(
#                 'direction',
#                 'direction__give_away',
#                 'direction__give_away__bank'
#             )
#         )

#         if not contracts_qs.exists():
#             return Response(
#                 {"detail": "Контракты для данного мерчанта не найдены."},
#                 status=status.HTTP_404_NOT_FOUND
#             )
#         grouped = OrderedDict()
#         for c in contracts_qs:
#             d = c.direction
#             key = str(d.id)
#             if key not in grouped:
#                 grouped[key] = {
#                     'direction_id': key,
#                     'symbol': d.symbol.code,
#                     'give_away': {
#                         'id': d.give_away.id,
#                         'name': d.give_away.name,
#                         'code': d.give_away.code,
#                         'bank': {
#                             'id': d.give_away.bank.id if d.give_away.bank else None,
#                             'name': d.give_away.bank.name if d.give_away.bank else None,
#                             'logo': d.give_away.bank.logo.url if d.give_away.bank.logo else None,
#                         }
#                     },
#                     'contracts': []
#                 }
#             grouped[key]['contracts'].append({
#                 'contract_id': str(c.id),
#                 'fee': c.fee,
#                 'min_amount': c.min_amount,
#                 'max_amount': c.max_amount,
#                 'sla': c.sla,
#                 'lifetime_order': c.lifetime_order,
#             })

#         return Response({'directions': list(grouped.values())})

class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Остальной ваш ViewSet без изменений:
    GET /merchant/, GET /merchant/{pk}/, GET /merchant/{pk}/contracts/
    """
    queryset = Merchant.objects.filter(is_active=True)
    serializer_class = MerchantSerializer

    @action(detail=True, methods=['get'], url_path='contracts')
    def available_contracts(self, request, pk=None):
        # Получаем мерчанта или возвращаем 404
        merchant = get_object_or_404(Merchant, pk=pk)

        try:
            # Запрашиваем контракты, связанные с мерчантом
            contracts_qs = (
                MerchantContracts.objects
                .filter(merchant=merchant)
                .select_related(
                    'direction',
                    'direction__give_away',
                    'direction__give_away__bank'
                )
            )
        except Exception as e:
            # Логируем неожиданную ошибку при запросе к базе
            logger.error(f"Ошибка при запросе contracts для Merchant {pk}: {e}")
            return Response(
                {"detail": "Внутренняя ошибка сервера при получении контрактов."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Если контрактов нет — возвращаем понятное сообщение
        if not contracts_qs.exists():
            return Response(
                {"detail": "Контракты для данного мерчанта не найдены."},
                status=status.HTTP_404_NOT_FOUND
            )

        grouped = OrderedDict()
        try:
            for c in contracts_qs:
                d = c.direction
                # Если у направления нет give_away — пропускаем его
                if not d or not hasattr(d, 'give_away') or not d.give_away or not d.give_away.bank:
                    logger.warning(f"Direction {d.id if d else 'N/A'} не имеет give_away у Merchant {pk}")
                    continue

                key = str(d.id)
                if key not in grouped:
                    # Собираем информацию о направлении и банке
                    give_away = d.give_away
                    bank = give_away.bank  
                    grouped[key] = {
                        'direction_id': key,
                        'symbol': d.symbol.code if hasattr(d, 'symbol') and d.symbol else None,
                        'give_away': {
                            'id': give_away.id,
                            'name': give_away.name,
                            'code': give_away.code,
                            'bank': {
                                'id': bank.id if bank else None,
                                'name': bank.name if bank else None,
                                'logo': bank.logo.url if (bank and bank.logo) else None,
                            }
                        },
                        'contracts': []
                    }

                # Добавляем сам контракт в список
                grouped[key]['contracts'].append({
                    'contract_id': str(c.id),
                    'fee': c.fee,
                    'min_amount': c.min_amount,
                    'max_amount': c.max_amount,
                    'sla': c.sla,
                    'lifetime_order': c.lifetime_order,
                })
        except Exception as e:
            # Логируем любые ошибки во время формирования ответа
            logger.error(f"Ошибка при формировании списка контрактов для Merchant {pk}: {e}")
            return Response(
                {"detail": "Ошибка обработки данных контрактов."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Если после фильтрации не осталось ни одного направления (например, все без give_away), возвращаем 404
        if not grouped:
            return Response(
                {"detail": "Нет доступных направлений с банками для данного мерчанта."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Возвращаем сгруппированные данные
        return Response({'directions': list(grouped.values())}, status=status.HTTP_200_OK)
    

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
      2) Считаем signature = sha256(f"{login}:{sum}:{invid}:{api_key}")
      3) Собираем payload для внутреннего /api/order/
      4) POST /api/order/ и возвращаем клиенту его ответ
    """
    def post(self, request):
        data = request.data
        contract_id = data.get('contract_id')
        invid       = data.get('invid')
        sum_        = data.get('sum')

        logger.info(f"Получен запрос на создание заказа с contract_id={contract_id}, invid={invid}, sum={sum_}")

        # 1) Проверяем, что все поля есть
        if not all([contract_id, invid, sum_]):
            logger.warning("Отсутствуют обязательные поля contract_id, invid или sum")
            return Response(
                {"detail": "Отсутствуют обязательные поля contract_id, invid или sum"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2) Находим контракт и merchant
        try:
            contract = MerchantContracts.objects.get(pk=contract_id)
        except MerchantContracts.DoesNotExist:
            logger.error(f"Контракт с id={contract_id} не найден")
            return Response(
                {"detail": "Контракт не найден"},
                status=status.HTTP_404_NOT_FOUND
            )

        merchant = contract.merchant
        login = merchant.user_account.username
        api_key = merchant.user_account.api_key

        # 3) Генерируем подпись
        raw = f"{login}:{sum_}:{invid}:{api_key}"
        signature = hashlib.sha256(raw.encode()).hexdigest()
        logger.info(f"Сгенерирована подпись: {signature}")

        # 4) Формируем тело запроса к внутреннему API
        internal_payload = {
            "contract": contract_id,
            "invid": invid,
            "sum": sum_,
            "signature": signature,
        }
        logger.info(f"Формируем внутренний запрос с payload: {internal_payload}")
        print(f"Формируем внутренний запрос с payload: {internal_payload}")
        # 5) Отправляем запрос во внутренний /api/order/
        internal_url = request.build_absolute_uri("/api/order/")
        headers = {
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(internal_url, json=internal_payload, headers=headers)
            logger.info(f"Ответ внутреннего API /api/order/: статус {resp.status_code}")
        except Exception as e:
            logger.error(f"Ошибка при запросе к внутреннему API /api/order/")
            return Response(
                {"detail": "Ошибка при обращении к внутреннему API"},
                status=status.HTTP_502_BAD_GATEWAY
            )

        if resp.status_code not in (200, 201):
            logger.error(f"Внутренний API вернул ошибку: {resp.status_code}")
            return Response(
                {"detail": f"Ошибка при создании заказа"},
                status=status.HTTP_502_BAD_GATEWAY
            )

        # 6) Возвращаем клиенту JSON с данными из внутреннего API
        try:
            resp_json = resp.json()
        except Exception as e:
            logger.error(f"Ошибка парсинга JSON из ответа внутреннего API: {e}")
            return Response(
                {"detail": "Ошибка обработки ответа внутреннего API"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        logger.info(f"Успешно создан заказ с данными: {resp_json}")

        return Response(resp_json, status=resp.status_code)