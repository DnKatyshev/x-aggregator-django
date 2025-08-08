import hashlib
import hmac
import json
import logging
from typing import Optional

from django.http import HttpRequest
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import exceptions, status

from FinanceApp.models import Orders
from FinanceApp.serializers import find_trader_range, get_best_requisite, order_create
from MerchantApp.models import Merchant, MerchantContracts, MerchantBanks
from config.settings import HM_AUTH_TOKEN, HM_SIGN_TOKEN

logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


class HoneyMoney:
    def __init__(self, api_key=HM_AUTH_TOKEN, secret_key=HM_SIGN_TOKEN):
        self.api_key = api_key
        self.secret_key = secret_key

    def get_banks(self):
        return [
            "HUMO (УЗ)",
            "Uzum Bank",
            "Абсолют Банк",
            "Аверс",
            "Авито Кошелёк",
            "Автоградбанк",
            "Автоторгбанк",
            "АГОРА",
            "АГРОПРОМКРЕДИТ",
            "Азиатско-Тихоокеанский Банк",
            "Ак Барс Банк",
            "Акибанк",
            "Алеф-Банк",
            "Алмазэргиэнбанк",
            "АЛТЫНБАНК",
            "Альфа-Банк",
            "Амра-банк",
            "АПРА",
            "АРЕСБАНК",
            "БАЛТИНВЕСТБАНК",
            "Банк",
            "Банк Авангард",
            "Банк Агророс",
            "Банк Акцепт",
            "Банк Александровский",
            "Банк Арванд (TJ)",
            "Банк БКФ",
            "Банк Вологжанин",
            "Банк ВТБ",
            "Банк Глобус",
            "Банк ДАЛЕНА",
            "Банк ДОМ.РФ",
            "Банк Екатеринбург",
            "Банк Заречье",
            "Банк ЗЕНИТ",
            "Банк Интеза",
            "Банк ИТУРУП",
            "Банк Йошкар-Ола",
            "Банк Казани",
            "Банк Компаньон (KG)",
            "Банк Кремлевский",
            "Банк Кузнецкий",
            "Банк Левобережный",
            "Банк МБА-МОСКВА",
            "Банк Оранжевый",
            "БАНК ОРЕНБУРГ",
            "Банк Открытие",
            "Банк Пермь",
            "Банк Пойдём!",
            "Банк Приморье",
            "Банк Развитие-Столица",
            "Банк Раунд",
            "Банк РМП",
            "Банк Россия",
            "Банк РСИ",
            "Банк Русский Стандарт",
            "Банк Санкт-Петербург",
            "Банк Саратов",
            "Банк Синара",
            "Банк Точка",
            "Банк ФИНАМ",
            "Банк Финсервис",
            "Банк Хлынов",
            "Банк Хумо (TJ)",
            "Банк ЧБРР",
            "Банк Эсхата",
            "Банк Эсхата (TJ)",
            "ББР Банк",
            "Белгородсоцбанк",
            "Береке Банк",
            "БКС Банк",
            "Бланк банк",
            "БМ-Банк",
            "Братский АНКБ",
            "БыстроБанк",
            "Вайлдберриз Банк",
            "ВБРР",
            "Венец",
            "ВЛАДБИЗНЕСБАНК",
            "ВУЗ-банк",
            "Газпромбанк",
            "Газтрансбанк",
            "Газэнергобанк",
            "Гарант-Инвест",
            "Генбанк",
            "Геобанк",
            "ГОРБАНК",
            "ГУТА-БАНК",
            "Дальневосточный банк",
            "Датабанк",
            "Девон-Кредит",
            "Держава",
            "Джей энд Ти Банк",
            "Долинск",
            "Донкомбанк",
            "Дортрансбанк",
            "Душанбе Сити",
            "ЕАТПБанк",
            "ЕВРОАЛЬЯНС",
            "ЕВРОФИНАНС МОСНАРБАНК",
            "Енисей Банк",
            "Ермак",
            "Желдорбанк",
            "ЖИВАГО БАНК",
            "Запсибкомбанк",
            "Земский банк",
            "Инбанк",
            "Инвестиционный Кооперативный Банк",
            "Инвестторгбанк",
            "Ингосстрах Банк",
            "Интерпрогрессбанк",
            "ИНТЕРПРОМБАНК",
            "Ишбанк",
            "Камкомбанк",
            "Капитал-Кредит",
            "КИВИ Банк",
            "Кошелев-Банк",
            "Кредит Европа Банк (Россия)",
            "Кредит Урал Банк",
            "Крокус-Банк",
            "КС БАНК",
            "Кубань Кредит",
            "Кубаньторгбанк",
            "Кузнецкбизнесбанк",
            "Ланта-Банк",
            "Локо-Банк",
            "М-10",
            "м10 (Азербайджан)",
            "Международный банк (TJ)",
            "МЕЖДУНАРОДНЫЙ ФИНАНСОВЫЙ КЛУБ",
            "Металлинвестбанк",
            "МЕТКОМБАНК",
            "Мир Бизнес Банк",
            "Мир Привилегий",
            "Мобильная карта",
            "Модульбанк",
            "МОРСКОЙ БАНК",
            "МОСКВА-СИТИ",
            "Московский Кредитный Банк",
            "МОСКОМБАНК",
            "Москоммерцбанк",
            "Мособлбанк",
            "МТИ Банк",
            "МТС-Банк",
            "МТС Деньги",
            "Муниципальный Камчатпрофитбанк",
            "Нацинвестпромбанк",
            "Национальный Коммерческий Банк",
            "Национальный стандарт",
            "НБД-Банк",
            "НБКО Васл (TJ)",
            "НИКО-БАНК",
            "НК Банк",
            "НКО-Монета",
            "Новикомбанк",
            "Новобанк",
            "НОВОКИБ",
            "Новый век",
            "Новый Московский Банк",
            "НОКССБАНК",
            "Норвик Банк",
            "НРБанк",
            "НС Банк",
            "Объединенный капитал",
            "ОЗОН Банк",
            "ОТП Банк",
            "Первый Инвестиционный Банк",
            "Платежный конструктор",
            "Почта Банк",
            "Примсоцбанк",
            "Приобье",
            "Прио-Внешторгбанк",
            "ПроБанк",
            "Промсвязьбанк",
            "Промсельхозбанк",
            "ПСКБ",
            "Райффайзенбанк",
            "РЕАЛИСТ БАНК",
            "Ренессанс Кредит",
            "РЕСО Кредит",
            "Республиканский Кредитный Альянс",
            "РНКБ Банк",
            "РНКО Платежный Центр",
            "Росбанк",
            "РосДорБанк",
            "РОССИТА-БАНК",
            "РостФинанс",
            "Роял Кредит Банк",
            "РСХБ",
            "РУСНАРБАНК",
            "Русский Банк Сбережений",
            "Русьуниверсалбанк",
            "САРОВБИЗНЕСБАНК",
            "СберБанк",
            "Свой Банк",
            "СДМ-Банк",
            "Севастопольский Морской банк",
            "Севергазбанк",
            "Северный Народный Банк",
            "СЕРВИС РЕЗЕРВ",
            "СИБСОЦБАНК",
            "СИНКО-БАНК",
            "Ситибанк",
            "СЛАВИЯ банк",
            "СМП Банк",
            "Снежинский",
            "Совкомбанк",
            "Солидарность",
            "Солид Банк",
            "СОЦИУМ-БАНК",
            "Спитамен Банк (TJ)",
            "СтавропольПромСтройБанк",
            "СТРОЙЛЕСБАНК",
            "Сургутнефтегазбанк",
            "Таврический Банк",
            "Тамбовкредитпромбанк",
            "ТАТСОЦБАНК",
            "Т-Банк",
            "ТЕНДЕР-БАНК",
            "Тимер Банк",
            "Тольяттихимбанк",
            "Томскпромстройбанк",
            "Транскапиталбанк",
            "Трансстройбанк",
            "УБРиР",
            "Углеметбанк",
            "УРАЛПРОМБАНК",
            "Уралсиб",
            "Урал ФД",
            "Уралфинанс",
            "ФОРА-БАНК",
            "Форштадт",
            "Фридом Финанс",
            "Хакасский муниципальный банк",
            "Хоум Банк",
            "Центральный банк Российской Федерации",
            "Центр-Инвест",
            "ЦентроКредит",
            "Цифра банк",
            "ЦМРБанк",
            "ЦУПИС",
            "Челиндбанк",
            "Челябинвестбанк",
            "Экономбанк",
            "ЭКСИ-Банк",
            "Экспобанк",
            "Элита",
            "Энергобанк",
            "Энергомашбанк",
            "ЭНЕРГОТРАНСБАНК",
            "ЮГ-Инвестбанк",
            "ЮМани",
            "ЮниКредит Банк",
            "Юнистрим Банк",
            "Яндекс Банк",
            "ЯРИНТЕРБАНК",
        ]


class HeaderTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth: str = request.headers.get("Authorization", "")
        signature = request.headers.get("X-Signature", "")
        if not auth or not signature:
            raise exceptions.AuthenticationFailed("Missing auth key or signature")
        api_key = auth.split(" ")[-1]
        if api_key != HoneyMoney().api_key:
            raise exceptions.AuthenticationFailed("Invalid API token")
        try:
            merchant = Merchant.objects.get(title="HoneyMoney")
        except Merchant.DoesNotExist:
            raise exceptions.AuthenticationFailed("Merchant not found")

        raw_body = request.body.decode("utf-8") if request.body else ""
        expected_signature = self._generate_hmac_signature(raw_body, HoneyMoney().secret_key, request.path + request.META.get("QUERY_STRING", ""))

        if expected_signature != signature:
            logger.info(f"Invalid signature: {expected_signature}, {raw_body} - {signature}")
            raise exceptions.AuthenticationFailed("Invalid signature")
        return merchant, None

    def _generate_hmac_signature(self, request_body: str, secret: str, path_and_query: str = None) -> str:
        signature_string = request_body if not path_and_query else request_body + path_and_query
        return hmac.new(secret.encode("utf-8"), signature_string.encode("utf-8"), hashlib.sha256).hexdigest()


class HoneyMoneyView(APIView):
    authentication_classes = [HeaderTokenAuthentication]

    def post(self, request, transaction, key, *args, **kwargs):
        start = timezone.now()
        request_data = request.data
        request_data.update({"payment_method": key, "transaction": transaction})
        clean_data: HoneyMoneyDataMap = HoneyMoneyDataMap(request.data)
        merchant: Merchant = request.user  # user здесь заменен мерчантом в authentication_classes
        txn_logger.info(f"Creating order: Создаем заявку {clean_data.invid}")
        merchant_contract = MerchantContracts.objects.filter(
            merchant=merchant,
            merchant__is_active=True,
            asset__code=clean_data.asset,
            ways__code=clean_data.payment_method,
            min_amount__lte=clean_data.incoming_amount,
            max_amount__gte=clean_data.incoming_amount,
        ).first()
        if not merchant_contract:
            txn_logger.info("Create order failed: Контракт мерчанта не найден", extra={"start_time": start, "merchant": merchant})
            raise exceptions.ValidationError("Контракт мерчанта не найден")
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
        if clean_data.raw.get("bankName", None):
            if clean_data.bank:
                if merchant_bank.code != clean_data.bank:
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
        match clean_data.payment_method:
            case "card":
                payload = {
                    "id": str(created_order.id),
                    "cardNumber": created_order.requisite.card_number.replace(" ", ""),
                    "owner": created_order.requisite.fio,
                    "bankName": merchant_bank.code,
                }
            case "sbp":
                payload = {
                    "id": str(created_order.id),
                    "phoneNumber": created_order.requisite.phone_number.replace(" ", "").replace("-", ""),
                    "owner": created_order.requisite.fio,
                    "bankName": merchant_bank.code,
                }
            case "bank_account":
                payload = {
                    "id": str(created_order.id),
                    "accountNumber": created_order.requisite.phone_number.replace(" ", "").replace("-", ""),
                    "owner": created_order.requisite.fio,
                    "bankName": merchant_bank.code,
                }
            case "nspk":
                payload = {"id": str(created_order.id), "paymentLink": "", "amount": 0}
            case "cross-border":
                payload = {
                    "id": str(created_order.id),
                    "phoneNumber": created_order.requisite.phone_number.replace(" ", "").replace("-", ""),
                    "owner": created_order.requisite.fio,
                    "bankName": merchant_bank.code,
                    "amount": 1003,
                    "countryName": "Таджикистан",
                }
            case _:
                return Response({"error": "Invalid payment method"}, status=status.HTTP_400_BAD_REQUEST)
        sign = HeaderTokenAuthentication()._generate_hmac_signature(json.dumps(payload), HoneyMoney().secret_key)
        return Response(payload, status=status.HTTP_200_OK, headers={"Authorization": "Bearer " + HoneyMoney().api_key, "X-Signature": sign})

    def get(self, request, transaction, key, *args, **kwargs):
        try:
            order = Orders.objects.get(invid=key)
        except Orders.DoesNotExist:
            raise exceptions.ValidationError(f"Order with id={key} not found")
        hm = HoneyMoney()
        status_reverse = {v: k for k, v in HoneyMoneyDataMap({}).STATUS_MAPPING.items()}
        payload = {"id": str(order.id), "amount": order.incoming_amount, "status": status_reverse.get(order.status)}
        sign = HeaderTokenAuthentication()._generate_hmac_signature(json.dumps(payload), hm.secret_key)
        return Response(payload, status=status.HTTP_200_OK, headers={"Authorization": "Bearer " + hm.api_key, "X-Signature": sign})


class HoneyMoneyDataMap:
    STATUS_MAPPING = {
        "PENDING": Orders.Status.PENDING,
        "SUCCESSFUL": Orders.Status.COMPLETED,
        "DENIED": Orders.Status.CANCELED,
        # "appeal": Orders.Status.DISPUTE,
    }
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "sbp": "sbp",
        "account": "",
        "qr-nspk": "",
        "cross-border": "",
    }
    OPERATION_TYPE = {
        "payments": "in",
        "withdrawals": "out",
    }

    def __init__(self, raw: dict, new: bool = True) -> None:
        self.raw = raw or {}
        self.new = new

        self.invid = self._invid()
        self.status = self._status()
        self.operation = self._operation()
        self.payment_method = self._payment_method()
        self.incoming_amount = self._incoming_amount()
        self.rate = self._rate()
        self.asset = self._asset()
        self.ttl = self._ttl()
        self.bank = self._bank()

    def _invid(self) -> str:
        return self.raw.get("hmId")

    def _status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("payment_status"), "")

    def _payment_method(self) -> str:
        return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("payment_method"), "")

    def _operation(self) -> str:
        return self.OPERATION_TYPE.get(self.raw.get("transaction"), "")

    def _incoming_amount(self) -> float:
        return float(self.raw.get("amount", 0.0))

    def _rate(self) -> float:
        return float(self.raw.get("currencyRate", 0.0))

    def _ttl(self) -> int:
        return self.raw.get("ttl", 0)

    def _asset(self) -> str:
        return self.raw.get("currency", "")

    def _bank(self) -> str:
        bank = self.raw.get("bankName", {})
        merchant_bank = MerchantBanks.objects.filter(merchant__title="HoneyMoney", code=bank).first() if bank else []
        goatx_bank = merchant_bank.goatx_bank if merchant_bank else ""
        return goatx_bank.code if goatx_bank else ""
