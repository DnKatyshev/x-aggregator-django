import hashlib
import hmac
import json
import logging

from django.db.models import Q
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import exceptions, status

from FinanceApp.models import Orders
from FinanceApp.serializers import find_trader_range, get_best_requisite, order_create
from MainApp.models import Way
from MerchantApp.models import Merchant, MerchantContracts, MerchantBanks
from config.settings import WELLBIT_API_KEY, WELLBIT_SECRET

logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


class Wellbit:
    def __init__(self, api_key=WELLBIT_API_KEY, secret_key=WELLBIT_SECRET):
        self.api_key = api_key
        self.secret_key = secret_key

    def get_banks(self):
        return [
            {"bank_name": "Т-Банк (Тинькоф)", "bank_code": "TCSBRUB"},
            {"bank_name": "Сбербанк", "bank_code": "SBERRUB"},
            {"bank_name": "ВТБ", "bank_code": "TBRUB"},
            {"bank_name": "Альфа Банк", "bank_code": "ACRUB"},
            {"bank_name": "Райффайзен", "bank_code": "RFBRUB"},
            {"bank_name": "Росбанк", "bank_code": "ROSBRUB"},
            {"bank_name": "Синара", "bank_code": "SNRRUB"},
            {"bank_name": "Кредит Урал Банк", "bank_code": "KUBRUB"},
            {"bank_name": "Ренессанс Кредит", "bank_code": "RSSBRUB"},
            {"bank_name": "Промсвязьбанк", "bank_code": "PSBRUB"},
            {"bank_name": "Газпромбанк", "bank_code": "GPBRUB"},
            {"bank_name": "Ozon Банк", "bank_code": "OZONBRUB"},
            {"bank_name": "Совкомбанк", "bank_code": "SVCMBRUB"},
            {"bank_name": "ОТП Банк", "bank_code": "OTPBRUB"},
            {"bank_name": "Яндекс банк", "bank_code": "YANDXBRUB"},
            {"bank_name": "Россельхозбанк", "bank_code": "RSHBRUB"},
            {"bank_name": "Уралсиб", "bank_code": "URSBRUB"},
            {"bank_name": "МТС Банк", "bank_code": "MTSBRUB"},
            {"bank_name": 'Банк "Венец"', "bank_code": "VNTSRUB"},
            {"bank_name": "Почта Банк", "bank_code": "POSTBRUB"},
            {"bank_name": "Промсвязьбанк", "bank_code": "PSBRUB"},
            {"bank_name": "Челябинвестбанк", "bank_code": "CHINVBRUB"},
            {"bank_name": "Вайлдберриз Банк", "bank_code": "WBRUB"},
            {"bank_name": "Транскапиталбанк", "bank_code": "TRKBRUB"},
            {"bank_name": "Фора Банк", "bank_code": "FORARUB"},
            {"bank_name": "Акбарс банк", "bank_code": "AKBRSRUB"},
            {"bank_name": "МТС Деньги", "bank_code": "MTSDRUB"},
            {"bank_name": "БКС Банк", "bank_code": "BKSRUB"},
            {"bank_name": "Московский Кредитный Банк", "bank_code": "MKBRUB"},
            {"bank_name": "Банк Авангард", "bank_code": "AVBRUB"},
            {"bank_name": "ЮMoney", "bank_code": "YAMRUB"},
            {"bank_name": "Банк Русский Стандарт", "bank_code": "RUSSTRUB"},
            {"bank_name": "Банк Санкт-Петербург", "bank_code": "BSPBRUB"},
            {"bank_name": "Банк Россия", "bank_code": "RUSBNKRUB"},
            {"bank_name": "Свой Банк", "bank_code": "SVOIRUB"},
            {"bank_name": "Банк «Кубань Кредит»", "bank_code": "KKBRUB"},
            {"bank_name": "КБЭР Банк Казани", "bank_code": "KBRRUB"},
            {"bank_name": "ББР Банк", "bank_code": "BBRBRUB"},
            {"bank_name": "Убрир", "bank_code": "UBRRRUB"},
            {"bank_name": "Юнистрим", "bank_code": "UNSTRMRUB"},
            {"bank_name": "Левобережный", "bank_code": "LVBRJNRUB"},
            {"bank_name": "Банк ДОМ.РФ", "bank_code": "DOMRFRUB"},
            {"bank_name": "Азиатско-Тихоокеанский банк", "bank_code": "AZAYTIHOOCEANRUB"},
            {"bank_name": "Сургутнефтегазбанк", "bank_code": "SURGTNFTRUB"},
            {"bank_name": "РНКБ Банк", "bank_code": "RNKBRUB"},
            {"bank_name": "Зенит Банк", "bank_code": "ZENRUB"},
            {"bank_name": "Цифра Банк", "bank_code": "CIFRUB"},
            {"bank_name": "ГЕНБАНК", "bank_code": "GENRUB"},
            {"bank_name": "Ингосстрах Банк", "bank_code": "INGRUB"},
            {"bank_name": "Банк Пойдём!", "bank_code": "BPDRUB"},
            {"bank_name": "Экспобанк", "bank_code": "EXRUB"},
            {"bank_name": "УглеметБанк", "bank_code": "UMRUB"},
            {"bank_name": "НовикомБанк", "bank_code": "NOVRUB"},
            {"bank_name": "РосДорБанк", "bank_code": "RDORRUB"},
            {"bank_name": "Солидарность Банк", "bank_code": "SOLRUB"},
            {"bank_name": "Локо Банк", "bank_code": "LOKRUB"},
            {"bank_name": "ВБРР", "bank_code": "VBRRUB"},
            {"bank_name": "Сибсоцбанк", "bank_code": "SIBCRUB"},
            {"bank_name": "Точка Банк", "bank_code": "TOCHRUB"},
            {"bank_name": "Капитал Банк", "bank_code": "KAPRUB"},
            {"bank_name": "Хоум Кредит", "bank_code": "HMERUB"},
            {"bank_name": "Казань Банк", "bank_code": "KZNRUB"},
            {"bank_name": "Трансстройбанк", "bank_code": "TRSRUB"},
            {"bank_name": "Кредит Европа Банк", "bank_code": "CREURUB"},
            {"bank_name": "Абсолют", "bank_code": "ABSLRUB"},
            {"bank_name": "Банк ФинСервис", "bank_code": "FINRUB"},
            {"bank_name": "А-Мобаил Кошелек", "bank_code": "AMOBRUB"},
            {"bank_name": "VK Pay", "bank_code": "VKPRUB"},
            {"bank_name": "Датабанк", "bank_code": "DATRUB"},
            {"bank_name": "Челиндбанк", "bank_code": "CHINDRUB"},
            {"bank_name": "Норвик Банк", "bank_code": "NORVRUB"},
            {"bank_name": "Банк МБА-МОСКВА", "bank_code": "MBARUB"},
            {"bank_name": "Центр-инвест Банк", "bank_code": "CIBRUB"},
            {"bank_name": "Банк Хлынов", "bank_code": "HLNVBRUB"},
            {"bank_name": "Долинск Банк", "bank_code": "DLNSKRUB"},
            {"bank_name": "Банк Мир Привелегий", "bank_code": "mpbankrub"},
            {"bank_name": "Тимер Банк", "bank_code": "TIMRUB"},
            {"bank_name": "Банк Итуруп", "bank_code": "ITURRUB"},
            {"bank_name": "Северный Народный Банк", "bank_code": "SEVERRUB"},
            {"bank_name": "Реалист Банк", "bank_code": "REALISTRUB"},
            {"bank_name": "Миллионбанк", "bank_code": "MILLRUB"},
            {"bank_name": "АКБ Приморье", "bank_code": "AKBPRUB"},
            {"bank_name": "АТБ", "bank_code": "ATBRUB"},
            {"bank_name": "Алмазэргиэнбанк", "bank_code": "ALMZRUB"},
            {"bank_name": "Энергобанк", "bank_code": "ENRGRUB"},
            {"bank_name": "БЖФ Банк", "bank_code": "BGFRUB"},
            {"bank_name": "Ренессанс банк", "bank_code": "RENSRUB"},
            {"bank_name": "КТБ", "bank_code": "KTBRUB"},
            {"bank_name": "ЦУПИС", "bank_code": "CUPRUB"},
            {"bank_name": "Контур банк", "bank_code": "KONTRUB"},
            {"bank_name": "Евроальянс банк", "bank_code": "EURALRUB"},
            {"bank_name": "Примсоцбанк", "bank_code": "PRSOCRUB"},
            {"bank_name": "Авито", "bank_code": "AVITORUB"},
            {"bank_name": "АКБ Ланта-Банк", "bank_code": "AKBLARUB"},
            {"bank_name": "Нокссбанк", "bank_code": "NOXRUB"},
            {"bank_name": "ЦБР", "bank_code": "CBRRUB"},
            {"bank_name": "Интеза банк", "bank_code": "INTZARUB"},
            {"bank_name": "Лучи", "bank_code": "LUCHIRUB"},
            {"bank_name": "ТКБ Банк", "bank_code": "TKBBRUB"},
        ]


class HeaderTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        api_key = request.headers.get("x-api-key")
        api_token = request.headers.get("x-api-token")

        if not api_key or not api_token:
            raise exceptions.AuthenticationFailed("Missing API key or token")

        try:
            merchant = Merchant.objects.get(title="Wellbit")
        except Merchant.DoesNotExist:
            raise exceptions.AuthenticationFailed("Merchant not found")

        raw_body = request.body.decode("utf-8") if request.body else ""
        expected_signature = self._generate_hmac_signature_with_sorting(Wellbit().secret_key, raw_body)

        if expected_signature != api_token:
            logger.info(f"Invalid API token: {expected_signature}, {raw_body} - {api_token}")
            raise exceptions.AuthenticationFailed("Invalid API token signature")
        return merchant, None

    def _generate_hmac_signature_with_sorting(self, secret_key: str, request_body) -> str:
        body_str = request_body.decode("utf-8") if isinstance(request_body, (bytes, bytearray)) else request_body
        try:
            data = json.loads(body_str) if isinstance(body_str, str) else request_body
        except (ValueError, TypeError):
            data = body_str
        normalized = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) if isinstance(data, (dict, list)) else str(data)
        return hmac.new(key=secret_key.encode("utf-8"), msg=normalized.encode("utf-8"), digestmod=hashlib.sha256).hexdigest()


class WellbitCreateView(APIView):
    authentication_classes = [HeaderTokenAuthentication]

    def post(self, request):
        start = timezone.now()
        clean_data = WellbitDataMap(request.data)
        merchant: Merchant = request.user  # user здесь заменен мерчантом в authentication_classes
        txn_logger.info(f"Creating order: Создаем заявку {clean_data.invid}")
        merchant_contracts = MerchantContracts.objects.filter(merchant_id=merchant, merchant__is_active=True)
        match merchant_contracts.count():
            case 0:
                txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                raise exceptions.ValidationError("Контракт мерчанта не найден")
            case 1:
                merchant_contract = merchant_contracts.first()
            case _:
                way_obj = Way.objects.filter(code=clean_data.payment_method).first()
                merchant_contract = merchant_contracts.filter(Q(asset__code="RUB") & Q(ways__in=[way_obj])).first()
                if not merchant_contract:
                    txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
                    raise exceptions.ValidationError("Контракт мерчанта не найден")
        if merchant_contract.min_amount > clean_data.incoming_amount > merchant_contract.max_amount:
            txn_logger.info("Create order failed: Заявка не подзодит под условия контракта", extra={"start_time": start, "merchant": merchant})
            raise exceptions.ValidationError("Заявка не подзодит под условия контракта")
        # merchant_contract = MerchantContracts.objects.filter(
        #     merchant=merchant,
        #     merchant__is_active=True,
        #     # asset__code=clean_data.asset,
        #     ways__code=clean_data.payment_method,
        #     min_amount__lte=clean_data.incoming_amount,
        #     max_amount__gte=clean_data.incoming_amount,
        # ).first()
        # if not merchant_contract:
        #     txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
        #     raise exceptions.ValidationError("Контракт мерчанта не найден")
        if clean_data.incoming_fee != merchant_contract.fee:
            txn_logger.info("Create order failed: Комиссия заявки не соответствует контракту", extra={"start_time": start, "merchant": merchant})
            raise exceptions.ValidationError("Комиссия заявки не соответствует контракту")
        ranges = find_trader_range(merchant_contract, clean_data.incoming_amount, clean_data.payment_method)
        if not ranges:
            txn_logger.info(
                "Create order failed: Нет доступных платежек по условию контракта",
                extra={"start_time": start, "merchant": merchant_contract.merchant.title},
            )
            raise exceptions.ValidationError("Нет доступных платежек по лимитам")
        order = get_best_requisite(merchant_contract, clean_data.incoming_amount, ranges, start, way_in=clean_data.payment_method)
        try:
            merchant_bank = MerchantBanks.objects.get(merchant=merchant, goatx_bank=order.requisite.currency.bank)
        except MerchantBanks.DoesNotExist:
            txn_logger.info(
                "Create order failed: Банк не найден",
                extra={"start_time": start, "merchant": merchant_contract.merchant.title},
            )
            raise exceptions.ValidationError("Банк не найден")
        if clean_data.raw.get("payment_bank"):
            if clean_data.bank:
                if order.requisite.currency.bank.code != clean_data.bank:
                    txn_logger.info(
                        f"Create order failed: Реквизит получен с другим банком {order.requisite.currency.bank.code}, но запрошенный банк {clean_data.bank}",
                        extra={"start_time": start, "merchant": merchant_contract.merchant.title},
                    )
                    raise exceptions.ValidationError("Нет доступных реквизитов по лимитам")
        created_order = order_create(order, clean_data.invid)
        txn_logger.info(
            f"Creating order: Заявка {clean_data.invid} создана, присвоен номер {order.id}",
            extra={"start_time": start, "merchant": merchant_contract.merchant.id},
        )
        req = created_order.requisite.card_number if clean_data.payment_method == "card" else created_order.requisite.phone_number
        response = request.data
        response.update({"payment_credential": req, "payment_credential_owner": created_order.requisite.fio, "payment_bank": merchant_bank.code})
        signature = HeaderTokenAuthentication()._generate_hmac_signature_with_sorting(Wellbit().secret_key, response)
        headers = {"x-api-key": Wellbit().api_key, "x-api-token": signature}
        return Response(response, status=status.HTTP_200_OK, headers=headers)


class WellbitGetView(APIView):
    authentication_classes = [HeaderTokenAuthentication]

    def post(self, request):
        clean_data = WellbitDataMap(request.data)
        try:
            order: Orders = Orders.objects.get(invid=clean_data.invid)
        except Orders.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)
        response = request.data
        status_reverse = {v: k for k, v in clean_data.STATUS_MAPPING.items()}
        response.update(
            {"payment_status": status_reverse.get(order.status)}
        )  # Возможно нужна проверка апиляций в случаях отмены после апеляции "chargeback"
        signature = HeaderTokenAuthentication()._generate_hmac_signature_with_sorting(Wellbit().secret_key, response)
        headers = {"x-api-key": Wellbit().api_key, "x-api-token": signature}
        return Response(response, status=status.HTTP_200_OK, headers=headers)


class WellbitStatusView(APIView):
    authentication_classes = [HeaderTokenAuthentication]

    def post(self, request):
        clean_data = WellbitDataMap(request.data)
        try:
            order: Orders = Orders.objects.get(invid=clean_data.invid)
        except Orders.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)
        # match clean_data.status:  # TODO Закомичен т.к. странно статус принимать от мерча
        #     case Orders.Status.PENDING:
        #         order.pending()
        #     case Orders.Status.CANCELED:
        #         order.canceled()
        #     case Orders.Status.COMPLETED:
        #         order.completed()
        #     case Orders.Status.DISPUTE:
        #         order.dispute()
        #     case _:
        #         return Response({"error": "No status"}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        return Response(request.data, status=status.HTTP_200_OK, headers=request.headers)


class WellbitDataMap:
    STATUS_MAPPING = {
        "new": Orders.Status.PENDING,
        "complete": Orders.Status.COMPLETED,
        "cancel": Orders.Status.CANCELED,
        "chargeback": "",  # Возврат.
        "appeal": Orders.Status.DISPUTE,
    }
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "sbp": "sbp",
    }

    def __init__(self, raw: dict, new=True):
        self.raw = raw or {}
        self.new = new

        self.invid = self._invid()
        self.status = self._status()
        self.payment_method = self._payment_method()
        self.incoming_amount = self._incoming_amount()
        self.outgoing_amount = self._outgoing_amount()
        self.rate = self._rate()
        self.incoming_fee = self._incoming_fee()
        self.ttl = self._ttl()
        self.bank = self._bank()

    def _invid(self):
        return self.raw.get("payment_id")

    def _status(self):
        return self.STATUS_MAPPING.get(self.raw.get("payment_status"), "")

    def _payment_method(self):
        return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("payment_type"), "")

    def _incoming_amount(self):
        return float(self.raw.get("payment_amount", 0.0))

    def _outgoing_amount(self):
        return float(self.raw.get("payment_amount_profit_usdt", 0.0))

    def _rate(self):
        return float(self.raw.get("payment_course", 0.0))

    def _incoming_fee(self):
        return float(self.raw.get("payment_fee_percent_profit", 0.0))

    def _ttl(self):
        return self.raw.get("payment_lifetime", "")

    def _bank(self) -> str:
        bank = self.raw.get("payment_bank", {})
        merchant_bank = MerchantBanks.objects.filter(merchant__title="Wellbit", code=bank).first() if bank else []
        goatx_bank = merchant_bank.goatx_bank if merchant_bank else ""
        return goatx_bank.code if goatx_bank else ""
