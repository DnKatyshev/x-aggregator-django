import hashlib
import json
import base64
import hmac
import httpx

from urllib.parse import urljoin
from AppealsApp.models import Appeal, File
from FinanceApp.models import Orders
from TraderApp.models import Trader
from config.settings import ENV_TYPE


def get_xpayments_client():
    api_key = Trader.objects.get(title="XPayments").api_platform
    return XPayments(api_key=api_key)


xp_api_key = get_xpayments_client


class XPayments:
    def __init__(self, api_key=xp_api_key):
        self.id_xp = "512" if ENV_TYPE != "development" else "44"
        self.login = "GOATX" if ENV_TYPE != "development" else "Goat"
        self.api_key = api_key

    def create_order(self, order: Orders) -> dict:
        data = {
            "currency": order.direction.give_away.asset.code,
            "merchant": self.id_xp,
            "invid": str(order.id),
            "sum": int(order.incoming_amount),
            "bank": order.direction.give_away.bank.code,
            "signature": self._signature(f"{self.login}:{int(order.incoming_amount)}:{order.id}:{self.api_key}"),
            "operation": "Пополнение",
        }
        if order.direction.give_away.asset.code != "RUB":
            data["operation"] = "Вывод"
            data["card"] = order.card
        return data

    def create_appeal(self, appeal: Appeal, order_id: str) -> dict:
        data = {
            "order": order_id,
        }
        appeal_files = File.objects.filter(order=appeal.order)
        image = appeal_files.filter(type="image").last()
        if image:
            data["image"] = [{"type": "image", "path": image.upload_url, "mime_type": image.mimetype}]
        video = appeal_files.filter(type="video").last()
        if video:
            data["video"] = [{"type": "video", "path": video.upload_url, "mime_type": video.mimetype}]
        document = appeal_files.filter(type="document").last()
        if document:
            data["document"] = [{"type": "document", "path": document.upload_url, "mime_type": document.mimetype}]
        return data

    def _signature(self, arg: str) -> str:
        """
        Хеширование сигнатуры sha256
        :param arg:
        :return:
        """
        return hashlib.sha256(arg.encode()).hexdigest()

    def get_banks(self) -> list:
        response = httpx.get("https://api.x-payments.me/api/banks")
        return response.json()


class Cryptopoly:
    """
    Клиент для интеграции с Merchant и Public API Cryptopoly.

    :param api_key: API-ключ мерчанта для заголовка X-Identity.
    :param api_secret: Секретный ключ для формирования X-Signature.12
    :param base_url: Базовый домен API
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = "https://api.cryptopoly.vip"):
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
            "notificationUrl": "https://goatx.me/api/order/receive-status/",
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

    def public_payment_methods(self, currency: str) -> dict:
        path = f"/api/public/payment-methods/{currency}"
        return self._public_request("GET", path)

    def get_attachment(self, attachment_id: str) -> bytes:
        path = f"/api/public/attachments/{attachment_id}"
        return self._public_request("GET", path)

    def get_qr_code_svg(self, invoice_id: str) -> str:
        path = f"/api/public/invoices/{invoice_id}/qr-code"
        return self._public_request("GET", path)
