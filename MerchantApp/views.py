# MerchantApp/views.py
import hashlib
import logging
import time
from collections import OrderedDict
from datetime import datetime, timezone
import traceback

import requests
from django.conf import settings
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from utils.invid_utils import generate_invid

from .models import Merchant, MerchantContracts
from .serializer import MerchantSerializer

logger = logging.getLogger(__name__)

TIME_THRESHOLD = 1000  # milliseconds


def test_signature_page(request):
    return render(request, "merchant_signature_test.html")


def main_view(request):
    """
    Рендерит шаблон main_site.html с React.
    """  # noqa: RUF002
    return render(request, "main/main_site.html", {"title": "Главная"})


class CheckSignatureView(APIView):
    def get(self, request):
        invid = request.query_params.get("invid")
        sum_ = request.query_params.get("sum")
        merchant_id = request.query_params.get("merchant_id")
        signature = request.query_params.get("signature")
        timestamp = request.query_params.get("timestamp")

        if not all([invid, sum_, merchant_id, signature, timestamp]):
            return render(request, "errors/missing_param.html", status=400)

        # Базовая проверка подписи
        merchant = get_object_or_404(Merchant, pk=merchant_id)
        if not merchant.user_account or not merchant.user_account.api_key:
            return Response({"detail": "Invalid merchant account"}, status=400)

        api_key = merchant.user_account.api_key

        current_time = int(datetime.now(timezone.utc).timestamp() * 1000)
        ts = int(timestamp)
        if abs(current_time - ts) > TIME_THRESHOLD:
            return render(request, "errors/signature_expired.html", status=400)

        raw = f"{sum_}:{invid}:{api_key}:{timestamp}:{merchant_id}"
        calc = hashlib.sha256(raw.encode()).hexdigest()
        if calc != signature:
            return Response({"detail": "Invalid signature"}, status=400)

        # Генерируем закодированный invid
        new_invid = generate_invid(invid, ts)

        # Формируем URL
        # base_url = "http://127.0.0.1:8000/merchant/"
        base_url = "https://goatx.me/merchant/"
        query = f"?sum={sum_}&invid={new_invid}&merchant_id={merchant_id}&timestamp={timestamp}&signature={signature}"
        return Response({"ok": True, "url": base_url + query})


class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /merchant/?invid=…&sum=…&merchant_id=…&signature=…&timestamp=…
    GET /merchant/, GET /merchant/{pk}/, GET /merchant/{pk}/contracts/
    """

    queryset = Merchant.objects.filter(is_active=True)
    serializer_class = MerchantSerializer

    @action(detail=True, methods=["get"], url_path="contracts")
    def available_contracts(self, request, pk=None):
        """
        Возвращает доступные направления с контрактами и подпись для фронтенда (если invid передан)
        """
        merchant = get_object_or_404(Merchant, pk=pk)

        try:
            # Запрашиваем контракты, связанные с мерчантом
            contracts_qs = (
                MerchantContracts.objects.filter(merchant=merchant)
                .select_related("direction", "direction__give_away", "direction__give_away__bank")
                .prefetch_related(
                    "ways",  # подгружаем связи many-to-many
                )
            )
        except Exception as e:
            # Логируем неожиданную ошибку при запросе к базе
            logger.error(f"Ошибка при запросе contracts для Merchant {pk}: {e}")
            return Response({"detail": "Внутренняя ошибка сервера при получении контрактов."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Если контрактов нет — возвращаем понятное сообщение
        if not contracts_qs.exists():
            return Response({"detail": "Контракты для данного мерчанта не найдены."}, status=status.HTTP_404_NOT_FOUND)

        # Опциональная подпись
        invid = request.query_params.get("invid")
        signature = None
        if invid:
            login = merchant.user_account.username
            api_key = merchant.user_account.api_key
            raw_sig = f"{login}:{invid}:{api_key}"
            signature = hashlib.sha256(raw_sig.encode()).hexdigest()

        grouped = OrderedDict()
        try:
            for c in contracts_qs:
                d = c.direction
                # Если у направления нет give_away — пропускаем его
                if not d or not hasattr(d, "give_away") or not d.give_away or not d.give_away.bank:
                    logger.warning(f"Direction {d.id if d else 'N/A'} не имеет give_away у Merchant {pk}")
                    continue

                key = str(d.id)
                if key not in grouped:
                    # Собираем информацию о направлении и банке
                    give_away = d.give_away
                    bank = give_away.bank
                    grouped[key] = {
                        "direction_id": key,
                        "symbol": d.symbol.code if hasattr(d, "symbol") and d.symbol else None,
                        "give_away": {
                            "id": give_away.id,
                            "name": give_away.name,
                            "code": give_away.code,
                            "bank": {
                                "id": bank.id if bank else None,
                                "name": bank.name if bank else None,
                                "logo": bank.logo.url if (bank and bank.logo) else None,
                            },
                        },
                        "contracts": [],
                    }
                way_items = [
                    {
                        "code": w.code,  # Код способа перевода, "sbp", "card", "bank_account"
                        "name": w.name,  # название, например "Система быстрых платежей(СБП)"
                    }
                    for w in c.ways.all()
                ]
                # Добавляем сам контракт в список
                grouped[key]["contracts"].append(
                    {
                        "contract_id": str(c.id),
                        "fee": c.fee,
                        "min_amount": c.min_amount,
                        "max_amount": c.max_amount,
                        "sla": c.sla,
                        "lifetime_order": c.lifetime_order,
                        "ways": way_items,
                    }
                )
        except Exception as e:
            # Логируем любые ошибки во время формирования ответа
            logger.error(f"Ошибка при формировании списка контрактов для Merchant {pk}: {e}")
            return Response({"detail": "Ошибка обработки данных контрактов."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Если после фильтрации не осталось ни одного направления (например, все без give_away), возвращаем 404
        if not grouped:
            return Response({"detail": "Нет доступных направлений с банками для данного мерчанта."}, status=status.HTTP_404_NOT_FOUND)
        response_data = {"directions": list(grouped.values())}
        # Возвращаем сгруппированные данные. Добавляем подпись, может быть None
        response_data["signature"] = signature

        if merchant.return_url:
            response_data["return_url"] = merchant.return_url
        return Response(response_data, status=status.HTTP_200_OK)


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
        contract_id = data.get("contract_id")
        invid = data.get("invid")
        sum_ = data.get("sum")
        way = data.get("way")

        logger.info(f"Получен запрос на создание заявки с contract_id={contract_id}, invid={invid}, sum={sum_} way={way}")

        # 1) Проверяем, что все поля есть
        if not all([contract_id, invid, sum_, way]):
            logger.warning("Отсутствуют обязательные поля contract_id, invid, way или sum")
            return Response({"detail": "Отсутствуют обязательные поля contract_id, invid или sum"}, status=status.HTTP_400_BAD_REQUEST)

        # 2) Находим контракт и merchant
        try:
            contract = MerchantContracts.objects.get(pk=contract_id)
        except MerchantContracts.DoesNotExist:
            logger.error(f"Контракт с id={contract_id} не найден")
            return Response({"detail": "Контракт не найден"}, status=status.HTTP_404_NOT_FOUND)

        merchant = contract.merchant
        login = merchant.user_account.username
        api_key = merchant.user_account.api_key

        # 3) Генерируем подпись
        raw = f"{login}:{sum_}:{invid}:{api_key}"
        signature = hashlib.sha256(raw.encode()).hexdigest()
        logger.info(f"Сгенерирована подпись: {signature}")

        # 4) Формируем тело запроса к внутреннему API
        internal_payload = {"contract": contract_id, "invid": invid, "sum": sum_, "signature": signature, "way": way}
        logger.info(f"Формируем внутренний запрос с payload: {internal_payload}")
        # 5) Отправляем запрос во внутренний /api/order/
        internal_url = request.build_absolute_uri("/api/order/")
        headers = {
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(internal_url, json=internal_payload, headers=headers, timeout=10)
            logger.info(f"Ответ внутреннего API /api/order/: статус {resp.status_code}")
            logger.debug(f"Тело ответа внутреннего API: {resp.text}")
        except Exception as e:
            logger.error(f"Ошибка при запросе к внутреннему API /api/order/: {e}")
            logger.error(traceback.format_exc())
            return Response({"detail": "Ошибка при обращении к внутреннему API", "error": str(e)}, status=status.HTTP_502_BAD_GATEWAY)

        # Если реквизиты не найдены
        if resp.status_code in (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND):
            return Response(
                {"detail": "Реквизиты не найдены. Попробуйте сделать запрос ещё раз, пожалуйста"},
                status=resp.status_code
            )
        
        if resp.status_code not in (200, 201):
            try:
                error_json = resp.json()
            except ValueError:
                error_json = resp.text
            logger.error(f"Внутренний API вернул ошибку {resp.status_code}: {error_json}")
            return Response({"detail": "Ошибка при создании заявки", "errors": error_json}, status=status.HTTP_502_BAD_GATEWAY)

        try:
            resp_json = resp.json()
        except ValueError as e:
            logger.error(f"Ошибка парсинга JSON из ответа внутреннего API: {e}")
            logger.error(f"Текст ответа: {resp.text}")
            return Response({"detail": "Ошибка обработки ответа внутреннего API", "raw": resp.text}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        logger.info(f"Успешно создана заявка с данными: {resp_json}")
        return Response(resp_json, status=resp.status_code)
