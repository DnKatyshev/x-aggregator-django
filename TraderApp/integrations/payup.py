import binascii
import hashlib
import json
import time
import httpx

from nacl.signing import SigningKey

from AppealsApp.models import Appeal
from FinanceApp.models import Orders
from config.settings import PAYUP_API_KEY, PAYUP_API_SECRET


class PayUp:
    def __init__(self, api_key: str=PAYUP_API_KEY, api_secret: str=PAYUP_API_SECRET):
        self.base_endpoint = "https://api.payup.ws"
        self.api_key = api_key
        self.api_secret = api_secret

    def _gen_sign(self, method: str, uri: str, payload: dict, private_key: str) -> (str, str):
        timestamp = str(int(time.time() * 1000))
        body_hash = hashlib.sha256(json.dumps(payload).encode("utf-8")).hexdigest()
        sign_string = f"{method}\n{uri}\n{timestamp}\n{body_hash}"

        private_key_bytes = binascii.unhexlify(private_key)
        signing_key = SigningKey(private_key_bytes)
        signature = signing_key.sign(sign_string.encode())

        return signature.signature.hex(), timestamp

    def _request(self, full_uri: str, payload=None, http_method: str="POST", body_schema: str="application/json"):
        if payload is None:
            payload = {}
        signature, timestamp = self._gen_sign(http_method, full_uri, payload, self.api_secret)

        headers = {
            "X-Api-Key": self.api_key,
            "X-Timestamp": timestamp,
            "X-Signature": signature,
            "Content-Type": body_schema,
        }

        response = httpx.request(http_method, self.base_endpoint + full_uri, headers=headers, content=json.dumps(payload).encode('utf-8'))
        print(response.status_code)
        print(response.text)
        print('X-Request-Id:', response.headers.get('X-Request-Id'))
        return response.json()


    def create_order(self):
        """
        Создает новый payin-ордер. Поддерживается только одна из двух стратегий:
        либо указание списка banks для подбора среди них, либо использование excluded_banks для исключения.
        По умолчанию, если ни одно из полей не передано, применяется стратегия с пустым исключением (excluded_banks) -
        подбор будет выполняться среди всех доступных банков для указанной валюты
        :return:

        Пример вебхука:
        {
          "data": {
            "amount": {
              "fiat_value": 0,
              "usdt_exchange_rate": 0,
              "usdt_value": 0
            },
            "created_at": "2019-08-24T14:15:22Z",
            "custom_order_id": "string",
            "disputes": [],
            "expires_at": "2019-08-24T14:15:22Z",
            "fee": {
              "amount": {
                "fiat_value": 0,
                "usdt_exchange_rate": 0,
                "usdt_value": 0
              },
              "tariff": {
                "percentage": 99,
                "value": 0
              }
            },
            "id": "string",
            "requisite": {
              "bank": {
                "currency": "RUB",
                "name": "string"
              },
              "holder": "string",
              "payment_method": "CARD",
              "value": "string"
            },
            "status": "PENDING",
            "updated_at": "2019-08-24T14:15:22Z",
            "webhook_url": "string"
          },
          "order_type": "PAYIN"
        }
        """
        uri = "/v1/payin"
        payload = {
            "amount": 3001,
            "banks": [],
            "currency": "RUB",
            "customer": {
                "id": "string",
            },
            "payment_method": "CARD",
            "webhook_url": "https://webhook.site/SomeID"
        }
        return self._request(uri, payload=payload)

    def get_order_detail(self, order: Orders):  # TODO Надо разобраться тут наш ид или их плодставлять
        """Возвращает информацию о payin-ордере."""
        uri = f"/v1/payin/{order.id}"
        return self._request(uri, http_method="GET")

    def get_banks(self):
        """Получение всех банков"""
        asset = 'RUB'
        uri = f"/v1/list/banks?currency={asset}"
        return self._request(uri, http_method="GET")

    def get_balance(self):
        """Получение баланса"""
        uri = "/v1/billing/balance"
        return self._request(uri, http_method="GET")

    def create_appeal(self, appeal: Appeal):    # TODO адаптировать под аппиляцию
        """Оспаривает статус существующего payin-ордера."""
        uri = f"/v1/payin/{appeal.order.id}/disput"
        payload = {
            "amount": 'float',
            "files": "bytes",
            "message": "string"
        }
        return self._request(uri, payload=payload, body_schema="multipart/form-data")

    def create_payout(self):
        """Создание нового payout-ордера."""
        uri = "/v1/payout"
        payload = {
            "amount": 'float',
            "currency": "string",
            "custom_order_id": "string",
            "customer": {
                "email": "string",
                "from_merchant_id": "string",
                "id": "string",
                "ip": "string",
                "login": "string",
                "registered_at": "2019-08-24T14:15:22Z",
                "screen_resolution": "string",
                "user_agent": "string"
            },
            "recipient": {
                "bank": {},
                "card_holder": "string",
                "payment_method": "CARD",
                "value": "string"
                },
            "webhook_url": "string"
        }
        return self._request(uri, payload=payload)

    def get_payout_detail(self, order: Orders): # TODO Надо разобраться тут наш ид или их плодставлять
        """Возвращает информацию о payout-ордере по custom_order_id"""
        uri = f"/v1/payout/custom_order_id/{order.id}"
        return self._request(uri, http_method="GET")

    def get_payout(self, order: Orders):    # TODO Надо разобраться тут наш ид или их плодставлять
        """Возвращает информацию о payout-ордере"""
        uri = f"/v1/payout/{order.id}"
        return self._request(uri, http_method="GET")

    def parse_invid(self, input_string):
        parts = input_string.split(" - ")
        if len(parts) == 2:
            return parts[0].strip()
        else:
            return

    def cancel_appeal(self, input_string):
        invid = self.parse_invid(input_string)
        if invid is None:
            return
        appeal = Appeal.objects.filter(order__invid=invid).first()
        if appeal is None:
            return False
        appeal.status = Appeal.Status.CANCELLED
        appeal.save()
        return True
