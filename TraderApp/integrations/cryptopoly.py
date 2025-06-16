import base64
import hashlib
import hmac
import json
from urllib.parse import urljoin

import httpx

from config.settings import CRYPTOPOLY_API_KEY, CRYPTOPOLY_SECRET
from FinanceApp.models import Orders
from TraderApp.models import Trader, TraderBanks


class Cryptopoly:
    """
    Клиент для интеграции с Merchant и Public API Cryptopoly.

    :param api_key: API-ключ мерчанта для заголовка X-Identity.
    :param api_secret: Секретный ключ для формирования X-Signature.12
    :param base_url: Базовый домен API
    """

    def __init__(self, api_key: str = CRYPTOPOLY_API_KEY, api_secret: str = CRYPTOPOLY_SECRET, base_url: str = "https://api.cryptopoly.vip"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base_url)

    def _sign(self, method: str, path: str, body: str = "") -> str:
        """
        Сформировать подпись X-Signature: Base64(HMAC-SHA1(method + full_url + body)).
        """
        url = urljoin(self.base_url, path)
        to_sign = method + url + body
        digest = hmac.new(self.api_secret.encode("utf-8"), to_sign.encode("utf-8"), hashlib.sha1).digest()
        return base64.b64encode(digest).decode("utf-8")

    def _merchant_request(self, method: str, path: str, json_data: dict = None) -> dict:
        """
        Отправить запрос к Merchant API с необходимыми заголовками.
        """
        body = json.dumps(json_data, separators=(",", ":")) if json_data else ""
        signature = self._sign(method, path, body)
        headers = {"Content-Type": "application/json", "X-Identity": self.api_key, "X-Signature": signature}
        response = self.client.request(method, path, headers=headers, json=json_data)
        response.raise_for_status()
        return response.json()

    def _request(self, method: str, path: str, json_data: dict = None):
        """
        Отправить запрос к Merchant API с необходимыми заголовками.
        """
        body = json.dumps(json_data, separators=(",", ":")) if json_data else ""
        signature = self._sign(method, path, body)
        headers = {"Content-Type": "application/json", "X-Identity": self.api_key, "X-Signature": signature}
        return headers, json_data

    def _public_request(self, method: str, path: str) -> dict:
        """
        Отправить запрос к Public API (доступно без ключей).
        """
        response = self.client.request(method, path)
        response.raise_for_status()
        return response.text if response.headers.get("Content-Type", "").startswith("image/") else response.json()

    # Merchant API Endpoints

    def create_order(self, order: Orders, trader: Trader, **kwargs):
        path = "/api/merchant/invoices"
        token_sign = f"{order.incoming_amount}:{order.id}:{trader.user_account.api_key}"
        data = {
            "type": "in",
            "amount": str(order.incoming_amount),
            "currency": order.direction.give_away.asset.code,
            "notificationUrl": f"https://goatx.me/api/order/order_webhook/{order.id!s}/",
            "notificationToken": hashlib.sha256(token_sign.encode()).hexdigest(),
            "internalId": str(order.id),
            # "userId": "uid-1",
            # "paymentOption": 'TO_CARD',
            # "paymentMethod": "sberbank",
            "startDeal": True,
        }
        data.update(kwargs)
        return self._request("POST", path, json_data=data)

    def create_invoice(self, type_: str, amount: str, currency: str, notificationUrl: str, notificationToken: str, **kwargs) -> dict:
        path = "/api/merchant/invoices"
        data = {"type": type_, "amount": amount, "currency": currency, "notificationUrl": notificationUrl, "notificationToken": notificationToken}
        data.update(kwargs)
        return self._merchant_request("POST", path, json_data=data)

    def get_invoice(self, invoice_id: str) -> dict:
        path = f"/api/merchant/invoices/{invoice_id}"
        return self._merchant_request("GET", path)

    def get_invoice_by_merchant(self, internal_id: str) -> dict:
        path = f"/api/merchant/invoices/merchantOrder/{internal_id}"
        return self._merchant_request("GET", path)

    def create_trade(self, invoice_id: str, **kwargs) -> dict:
        path = f"/api/merchant/invoices/{invoice_id}/trade"
        return self._merchant_request("POST", path, json_data=kwargs)

    def confirm_transfer(self, invoice_id: str, **kwargs) -> dict:
        path = f"/api/merchant/invoices/{invoice_id}/confirm"
        return self._merchant_request("POST", path, json_data=kwargs)

    def open_dispute(self, invoice_id: str, reason: str, **kwargs) -> dict:
        path = f"/api/merchant/invoices/{invoice_id}/dispute"
        data = {"reason": reason}
        data.update(kwargs)
        return self._merchant_request("POST", path, json_data=data)

    def list_store_accounts(self) -> dict:
        path = "/api/merchant/accounts"
        return self._merchant_request("GET", path)

    def withdraw(self, accountId: str, amount: str, **kwargs) -> dict:
        path = "/api/merchant/withdraw"
        data = {"accountId": accountId, "amount": amount}
        data.update(kwargs)
        return self._merchant_request("POST", path, json_data=data)

    def get_withdraw_info(self, withdrawal_id: str) -> dict:
        path = f"/api/merchant/withdraw/{withdrawal_id}"
        return self._merchant_request("GET", path)

    def list_payment_methods(self) -> dict:
        path = "/api/merchant/paymentMethods"
        return self._merchant_request("GET", path)

    def list_payment_channels(self) -> dict:
        path = "/api/merchant/paymentChannels"
        return self._merchant_request("GET", path)

    def list_currency_rates(self) -> dict:
        # Исправлен путь согласно документации
        path = "/api/merchant/currency-rates/current"
        return self._merchant_request("GET", path)

    def list_payment_variants(self) -> dict:
        path = "/api/merchant/paymentVariants"
        return self._merchant_request("GET", path)

    # Public API Endpoints
    def get_banks(self):
        # TODO Тут как вариант сделать перебор ассетов фиата
        return self.public_payment_methods()

    def public_payment_methods(self, currency: str = "RUB") -> dict:
        path = f"/api/public/payment-methods/{currency}"
        return self._public_request("GET", path)

    def get_attachment(self, attachment_id: str) -> bytes:
        path = f"/api/public/attachments/{attachment_id}"
        return self._public_request("GET", path)

    def get_qr_code_svg(self, invoice_id: str) -> str:
        path = f"/api/public/invoices/{invoice_id}/qr-code"
        return self._public_request("GET", path)


class CryptopolyDataMap:
    # {
    #     "id": "991a0e40-8cbd-405a-80fa-c84f2e4d5c6a",
    #     "internalId": "00001",
    #     "userId": "uid-1",
    #     "type": "in",
    #     "status": "new",
    #     "paymentMethod": "sberbank",
    #     "paymentOption": null,
    #     "paymentRequisites": null,
    #     "sum": {
    #         "amount": "1000.00",
    #         "currency": "RUB",
    #         "subunit": 2
    #     },
    #     "storeId": 1,
    #     "storeName": "Demo Test",
    #     "receivedSumFromTaker": null,
    #     "receivedSumFromMaker": null,
    #     "serviceFeeSum": null,
    #     "payoutSum": null,
    #     "createdAt": "2024-11-04T13:55:45+00:00",
    #     "expireAt": "2024-11-04T14:55:45+00:00",
    #     "updatedAt": "2024-11-04T13:58:34+00:00",
    #     "invoiceUrl": "http:\/\/pay.doamin.com\/invoice?id=991a0e40-8cbd-405a-80fa-c84f2e4d5c6a",
    #     "deals": [
    #         {
    #             "id": "595af0e7-261d-4451-b651-3cfeecc0755c",
    #             "type": "in",
    #             "status": "transfer_waiting",
    #             "paymentMethodName": "Сбербанк",
    #             "paymentMethod": "sberbank",
    #             "paymentOption": "SBP",
    #             "requisites": {
    #                 "requisites": "+7(996)777-99-77",
    #                 "holder": "holder name"
    #             },
    #             "canceledAt": "2024-11-04T14:25:48+00:00",
    #             "disputeAttachment": null,
    #             "disputeReason": null,
    #             "disputeReasonData": [],
    #             "payment": null,
    #             "rate": "99.23",
    #             "isActive": true,
    #             "qrCodeLink": "https:\/\/www.sberbank.com\/sms\/pbpn?requisiteNumber=79967779977"
    #         }
    #     ]
    # }
    STATUS_MAPPING = {
        "new": "",
        "transfer_waiting": Orders.Status.PENDING,
        "transfer_confirmed": "",
        "completed": Orders.Status.COMPLETED,
        "canceled": Orders.Status.CANCELED,
        "dispute": Orders.Status.PENDING,
    }
    operation_type = {
        "in": "IN",
        "out": "OUT",
    }
    PAYMENT_METHOD_MAPPING = {
        "TO_CARD": "card",
        "SBP": "sbp",
        "TO_ACCOUNT": "bank_account",
        "CROSS_BORDER": "",
    }

    def __init__(self, raw: dict):
        # print(raw)
        # print(raw.get("invoice", {}))
        self.raw = raw or {}
        if not self.raw.get("deals"):
            raise ValueError("Реквезиты не получены")

    def id(self) -> str:
        return self.raw.get("internalId", "").strip()

    def operation(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        return self.STATUS_MAPPING.get(deals.get("type", "").strip(), "")

    def payment_method(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        return self.PAYMENT_METHOD_MAPPING.get(deals.get("paymentOption"), "")

    def status(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        return self.STATUS_MAPPING.get(deals.get("status"), "")

    def incoming_amount(self) -> float:
        sum = self.raw.get("sum", {})
        return sum.get("amount", 0.0)

    def outgoing_amount(self) -> float:
        return 0.0

    def rate(self) -> float:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        return deals.get("rate", 0.0)

    def bank(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        trader_bank = (
            TraderBanks.objects.filter(trader__title="Cryptopoly", code=deals.get("paymentMethod")).first() if deals.get("paymentMethod") else []
        )
        return trader_bank.goatx_bank.code if trader_bank else ""

    def requisite_card(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        requisites = deals.get("requisites", {})
        return requisites.get("requisites", "").strip() if self.payment_method() == "card" else ""

    def requisite_phone(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        requisites = deals.get("requisites", {})
        return requisites.get("requisites", "").strip() if self.payment_method() == "sbp" else ""

    def requisite_bank_account(self) -> str:
        return ""

    def requisite_fio(self) -> str:
        deals = self.raw.get("deals", {})[0] if self.raw.get("deals") else {}
        requisites = deals.get("requisites", {})
        return requisites.get("holder", "").strip()

    def status_url(self) -> str:
        return self.raw.get("invoiceUrl", "").strip()

    def clean(self) -> dict:
        return {
            "id": self.id(),
            "operation": self.operation(),
            "payment_method": self.payment_method(),
            "status": self.status(),
            "incoming_amount": self.incoming_amount(),
            "outgoing_amount": self.outgoing_amount(),
            "rate": self.rate(),
            "bank": self.bank(),
            "requisite_card": self.requisite_card(),
            "requisite_phone": self.requisite_phone(),
            "requisite_bank_account": self.requisite_bank_account(),
            "requisite_fio": self.requisite_fio(),
            "status_url": self.status_url(),
        }

    def __str__(self) -> str:
        return str(self.clean())
