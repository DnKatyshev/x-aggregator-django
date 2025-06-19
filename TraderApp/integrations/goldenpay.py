import json
import re

import httpx

from config.settings import GOLDENPAY_API_KEY
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks


class GoldenPay:
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "sbp": "sbp",
        # "worldwide": "",
    }

    def __init__(self, api_key: str = GOLDENPAY_API_KEY):
        self.base_endpoint = "https://api.way2pay.su"
        self.api_key = api_key

    def _request(self, full_uri: str, payload=None, http_method: str = "POST", body_schema: str = "application/json"):
        headers, content = self._gen_header_and_payload(payload, body_schema)
        print(headers, content)
        response = httpx.request(http_method, self.base_endpoint + full_uri, headers=headers, content=json.dumps(content).encode("utf-8"))
        print(response.status_code)
        print(response.text)
        print(response.headers)
        return response.json()

    def _gen_header_and_payload(self, payload=None, body_schema: str = "application/json"):
        if payload is None:
            payload = {}
        headers = {
            "Authorization": f"{self.api_key}",
            "Content-Type": body_schema,
        }
        return headers, payload

    def create(self):
        uri = "/api/merchant/deposit/"
        payload = {
            "id": "dslkfahf122335sf2sdf923",
            "county": "RUS",
            "currency": "RUB",
            "amount": 2001.00,
            "webhook": "http://localhost:8000/",
            "method": "sbp",
            "mRate": 80.00,
        }
        return self._request(full_uri=uri, payload=payload)

    def create_order(self, order: Orders, way: str):
        payload = {
            "id": str(order.id),
            "county": order.country.code,
            "currency": order.direction.give_away.asset.code,
            "amount": order.incoming_amount,
            "method": self.PAYMENT_METHOD_MAPPING.get(way),  # sbp / card / worldwide
            "webhook": f"https://goatx.me/api/order/order_webhook/{str(order.id)}/",
            "client_id": str(order.merchant.id),
        }
        return self._gen_header_and_payload(payload=payload)

    def get_banks(self):
        return [
            "sberbank",
            "tbank",
            "vtb",
            "alpha",
            "raiff",
            "rshb",
            "yandex",
            "gab",
            "gaz",
            "psb",
            "sovkom",
            "mkb",
            "unicredit",
            "sinara",
            "avangard",
            "moneta",
            "wb",
            "unistream",
            "ozon",
            "umoney",
            "uralsib",
        ]


class GoldenPayDataMap:
    STATUS_MAPPING = {
        "confirmed": Orders.Status.COMPLETED,
        "caceled": Orders.Status.CANCELED,
        "pending": Orders.Status.PENDING,
        "dispute": Orders.Status.DISPUTE,
        "verify": "",
    }
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "sbp": "sbp",
        "worldwide": "",
    }

    def __init__(self, raw: dict):
        self.raw = raw or {}
        if not self.raw:
            raise ValueError("Реквезиты не получены")

    def id(self) -> str:
        return self.raw.get("id", "").strip()

    def operation(self) -> str:
        return ""

    def payment_method(self) -> str:
        pattern = re.compile(r"(?:\d{4} ?){4}")
        requisite = self.raw.get("requisite", {})
        number = requisite.get("number", "")
        return "card" if pattern.search(number) else "sbp"

    def status(self) -> str:
        return self.STATUS_MAPPING.get("pending", "")

    def incoming_amount(self) -> float:
        return self.raw.get("amount", 0.0)

    def outgoing_amount(self) -> float:
        return self.raw.get("amount_by_currency", 0.0)

    def rate(self) -> float:
        return self.raw.get("rate", 0.0)

    def bank(self) -> str:
        requisite = self.raw.get("requisite", {})
        trader_bank = TraderBanks.objects.filter(trader__title="Sweets", code=requisite.get("bank")).first() if requisite.get("bank") else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def requisite_card(self) -> str:
        requisite = self.raw.get("requisite", {})
        return requisite.get("number", "").strip() if self.payment_method() == "card" else ""

    def requisite_phone(self) -> str:
        requisite = self.raw.get("requisite", {})
        return requisite.get("number", "").strip() if self.payment_method() == "sbp" else ""

    def requisite_bank_account(self) -> str:
        return ""

    def requisite_fio(self) -> str:
        requisite = self.raw.get("requisite", {})
        return requisite.get("holder_name", "").strip()

    def status_url(self) -> str:
        return ""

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
