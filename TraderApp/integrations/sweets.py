import json

import httpx

from config.settings import SWEETS_API_KEY
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks


class Sweets:
    def __init__(self, api_key: str = SWEETS_API_KEY):
        self.base_endpoint = "https://api.sweetsfintech.com"
        self.api_key = api_key

    def _request(self, full_uri: str, payload=None, http_method: str = "POST", body_schema: str = "application/json"):
        headers, content = self._gen_header_and_payload(payload, body_schema)
        response = httpx.request(http_method, self.base_endpoint + full_uri, headers=headers, content=json.dumps(content).encode("utf-8"))
        print(response.status_code)
        print(response.text)
        print(response.headers)
        return response.json()

    def _gen_header_and_payload(self, payload=None, body_schema: str = "application/json"):
        if payload is None:
            payload = {}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": body_schema,
        }
        return headers, payload

    def create_order(self, order: Orders):
        payload = {
            "amount": order.incoming_amount,
            "type_pay": "c2c",  # sbp / c2c
            "deal_id": str(order.id),
            "client_id": str(order.merchant.id),
        }
        return self._gen_header_and_payload(payload=payload)


class SweetsDataMap:
    STATUS_MAPPING = {
        "Approved": Orders.Status.COMPLETED,
        "Declined": Orders.Status.CANCELED,
        "Pending": Orders.Status.PENDING,
        "Revoked": Orders.Status.DISPUTE,
    }
    PAYMENT_METHOD_MAPPING = {
        "c2c": "card",
        "sbp": "sbp",
    }

    def __init__(self, raw: dict):
        self.raw = raw or {}
        if not self.raw:
            raise ValueError("Реквезиты не получены")

    def id(self) -> str:
        return self.raw.get("deal_id", "").strip()

    def operation(self) -> str:
        return ""

    def payment_method(self) -> str:
        return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("type_pay").strip(), "")

    def status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("status").strip(), "")

    def incoming_amount(self) -> float:
        return self.raw.get("amount_rub", 0.0)

    def outgoing_amount(self) -> float:
        return self.raw.get("amount_usdt", 0.0)

    def rate(self) -> float:
        return self.raw.get("exchange_rate", 0.0)

    def bank(self) -> str:
        trader_bank = TraderBanks.objects.filter(trader__title="Sweets", code=self.raw.get("bank")).first() if self.raw.get("bank") else []
        return trader_bank.goatx_bank.code if trader_bank else ""

    def requisite_card(self) -> str:
        return self.raw.get("bank_details", "").strip() if self.payment_method() == "card" else ""

    def requisite_phone(self) -> str:
        return self.raw.get("bank_details", "").strip() if self.payment_method() == "sbp" else ""

    def requisite_bank_account(self) -> str:
        return ""

    def requisite_fio(self) -> str:
        return self.raw.get("full_name", "").strip()

    def status_url(self) -> str:
        return self.raw.get("result_url", "").strip()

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
