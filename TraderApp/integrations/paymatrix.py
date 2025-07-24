import pyotp
from urllib.parse import urljoin
from http import HTTPStatus
import httpx

from django.utils import timezone
from datetime import timedelta
from TraderApp.integrations.basic import DataMap
from config.settings import PAYMATRIX_OTP_TOKEN, PAYMATRIX_SSO_LOGIN
from FinanceApp.models import Orders
from TraderApp.models import Trader, TraderBanks
from MainApp.utils import is_phone_number


class Paymatrix:
    PAYMENT_METHOD_MAPPING = {
        "sbp": "SBP",
        "card": "Cards",
        # "nspk": "SBP_aquiring",
        # "CROSS_BORDER": "SBP_Transgran",
    }

    def __init__(self):
        self.base_url = "https://cryptoacquiring.paymatrix.me"
        self.sso_url = "https://sso.paymatrix.me"
        self.last_refreshed_api_key_credentials = None
        self.token_access = None
        self.sign_key = None
        self.api_key = self._get_api_key()
        self.client = httpx.Client(base_url=self.base_url)

    def _get_otp(self):
        otp = pyotp.TOTP(PAYMATRIX_OTP_TOKEN)
        return otp.now()

    def _retrieve_api_key_credentials(self):
        body = {"login": PAYMATRIX_SSO_LOGIN, "otp": self._get_otp()}
        response = httpx.post(f"{self.sso_url}/login", json=body)
        if response.status_code == HTTPStatus.OK:
            data = response.json()
            self.token_access = data.get("token_access")
            self.sign_key = data.get("sign_key")
            self.last_refreshed_api_key_credentials = timezone.now()
        return

    def _get_api_key_credentials(self):
        now = timezone.now()
        if self.last_refreshed_api_key_credentials is None or (now - self.last_refreshed_api_key_credentials) > timedelta(hours=18):
            self._retrieve_api_key_credentials()
        return {
            "token_access": self.token_access,
            "sign_key": self.sign_key,
        }

    def _get_api_key(self):
        headers = self._get_api_key_credentials()
        response = httpx.get(f"{self.sso_url}/refresh", headers=headers)
        if response.status_code == HTTPStatus.OK:
            return response.json()["token"]
        return

    def _signature(self):
        return {
            "token_access": self._get_api_key(),
            "Content-Type": "application/json",
        }

    def create(self):
        url = f"{self.base_url}/api/trades/make"

        data = {
            "amount": 1000.0,
            "currency_code": "RUB",
            "crypto_currency_code": "USDT",
            "payment_method": "SBP",
            "customer_id": "8ca9dfb1-2ab5-4884-9171-8a940ae787a7",
            "merchant_payment_id": "1111111",
            "sub_merchant_id": "37a292c6-4fy6-46b3-b1ef-e1a1b906179a",
        }
        response = httpx.post(url, headers=self._signature(), json=data)
        return response

    def create_order(self, order: Orders, way: str) -> dict:
        data = {
            "amount": float(order.incoming_amount),
            "currency_code": order.direction.give_away.asset.code,
            "crypto_currency_code": order.direction.receive.asset.code,
            "payment_method": self.PAYMENT_METHOD_MAPPING.get(way),
            "customer_id": str(order.merchant.id),
            "merchant_payment_id": order.invid,
            "sub_merchant_id": str(order.id),
        }
        headers = self._signature()
        return headers, data

    def get_banks(self) -> list:
        return [
            ("Akbars", "Ак Барс"),
            ("AlfaBank", "Альфа Банк"),
            ("MTSBank", "МТС Банк"),
            ("Orenburg", "Оренбург"),
            ("Otkritie", "Открытие"),
            ("Raiffeisen", "Райффайзенбанк"),
            ("Rosbank", "Росбанк"),
            ("Sberbank", "Сбербанк"),
            ("Sinara", "Синара"),
            ("Tinkoff", "Тинькофф"),
            ("UBRiR", "УБРиР"),
            ("Solidarnost", "Солидарность"),
            ("Rosselkhozbank", "Россельхоз"),
            ("Gazprombank", "Газпромбанк"),
            ("Uralsib", "Уралсиб"),
            ("GENBANK", "ГЕНБАНК"),
            ("Promsvyazbank", "Промсвязьбанк"),
            ("ROSSIYA", "РОССИЯ"),
            ("CHBDR", "Банк ЧБРР"),
            ("Ingosstrakh Bank", "Ингосстрах Банк"),
            ("Yandex Bank", "Яндекс Банк"),
            ("OTP Bank", "ОТП Банк"),
            ("Primsotsbank", "Примсоцбанк"),
            ("Bank VTB", "ВТБ"),
            ("FORA-BANK", "ФОРА-БАНК"),
            ("UNISTREAM BANK", "ЮНИСТРИМ"),
            ("Bank DOM.RF", "Банк ДОМ.РФ"),
            ("Sovcombank", "Совкомбанк"),
            ("Russian standard", "Русский Стандарт"),
            ("OZON Bank", "OZON банк"),
            ("CREDIT_BANK_OF_MOSCOW", "МКБ"),
            ("TRANSKAPITALBANK", "Транскапиталбанк"),
            ("BCS", "БКС"),
            ("ZENIT", "Зенит"),
            ("Center-invest Bank", "Центр- инвест"),
            ("RostFinance", "РостФинанс"),
            ("NICO-BANK", "НИКО-БАНК"),
            ("Forshtadt", "Форштадт"),
            ("ProBank", "ПроБанк"),
            ("Poidem!", "Пойдём!"),
            ("koshelev-bank", "КОШЕЛЕВ-БАНК"),
            ("sdm", "СДМ-Банк"),
            ("bystrobank", "БыстроБанк"),
            ("bank-hlynov", "КБ Хлынов"),
            ("expobank", "Экспобанк"),
            ("bancaintesa", "Банк Интеза"),
            ("mtsdengi", "МТС Деньги"),
            ("Amra", "Амра банк"),
            ("A-mobile", "а-мобаил"),
            ("Yandex Tips", "Яндекс Чаевые"),
            ("MBT", "Международный банк Таджикистана"),
            ("Avrora", "Аврора"),
            ("Spitamenbank", "Спитамен банк"),
            ("Eskhata", "Эсхата банк"),
            ("Amonatbonk", "Амонат банк"),
            ("Matin", "Матин банк"),
            ("Oriyonbonk", "Ориён банк"),
            ("Vasl", "Васл"),
        ]


class PaymatrixDataMap(DataMap):
    STATUS_MAPPING = {
        "opened": Orders.Status.PENDING,
        "paid": Orders.Status.PENDING,
        "closed": Orders.Status.COMPLETED,
        "cancelled timeout": Orders.Status.CANCELED,
        "cancelled user": Orders.Status.CANCELED,
        "cancelled duplicate": Orders.Status.CANCELED,
    }
    WHILE_LIST_IPS = [
        "128.140.81.78",
        "91.107.203.45",
        "95.216.145.104",
        "65.108.62.88",
        "37.27.32.128",
        "65.21.185.227",
        "37.27.25.21",
        "128.140.81.78",
        "",
    ]
    PAYMENT_METHOD_MAPPING = {""}
    """
    opened - создана
    paid - пользователь нажал кнопку оплачено, но заявка еще в пендинге
    closed - completed
    у остальных и так по названию понятно
    """

    def id(self) -> str:
        return self.raw.get("id", "")

    def operation(self) -> str:
        return "in"

    def payment_method(self) -> str:
        print(self.raw.get("pan"), is_phone_number(self.raw.get("pan")))
        if is_phone_number(self.raw.get("pan")):
            return "sbp"
        return "card"

    def status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("status"), "")

    def incoming_amount(self) -> float:
        return self.raw.get("cost", 0.0)

    def rate(self) -> float:
        return self.raw.get("base_rate_merch", 0.0)

    def bank(self) -> str:
        banks = self.raw.get("support_banks", {})
        if banks is None:
            return ""
        trader_bank = TraderBanks.objects.filter(trader__title="Paymatrix", code=banks[0]).first() if len(banks) > 0 else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def requisite_card(self) -> str:
        return self.raw.get("pan", "")

    def requisite_phone(self) -> str:
        return self.raw.get("phone", "")

    def requisite_fio(self) -> str:
        return self.raw.get("seller_name", "")

    def validate_signature(self):
        # нечего валидировать, у них нет сигнатуры
        return True
