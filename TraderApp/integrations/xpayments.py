import hashlib

import httpx

from AppealsApp.models import Appeal, File
from TraderApp.integrations.basic import DataMap
from TraderApp.integrations.registry import register_datamap, register_trader
from config.settings import ENV_TYPE, XPAYMENTS_API_KEY
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks


@register_trader("XPayments")
class XPayments:
    PAYMENT_METHOD_MAPPING = {
        "card": "any-bank",
        "sbp": "sbp",
        "bank_account": "account-transfer",
    }

    def __init__(self, api_key=XPAYMENTS_API_KEY):
        self.id_xp = "512" if ENV_TYPE != "development" else "44"
        self.login = "GOATX" if ENV_TYPE != "development" else "Goat"
        self.api_key = api_key

    def create_order(self, order: Orders, way: str) -> tuple[dict, dict]:
        data = {
            "currency": order.direction.give_away.asset.code,
            "merchant": self.id_xp,
            "invid": str(order.id),
            "sum": int(order.incoming_amount),
            "bank": self.PAYMENT_METHOD_MAPPING.get(way),  # order.direction.give_away.bank.code,
            "signature": self._signature(f"{self.login}:{int(order.incoming_amount)}:{order.id}:{self.api_key}"),
            "operation": "Пополнение",
        }
        if order.direction.give_away.asset.code != "RUB":
            data["operation"] = "Вывод"
            data["card"] = order.card
        return {}, data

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

    def check_order(self, order: Orders):
        data = {
            "merchant": self.id_xp,
            "invid": str(order.id),
            "signature": self._signature(f"{self.login}:{int(order.incoming_amount)}:{order.id}:{self.api_key}"),
        }
        response = httpx.post("https://api.xpayments.ru/api/orders/checkStatus", json=data)
        return response


@register_datamap("XPayments")
class XPaymentsDataMap(DataMap):
    STATUS_MAPPING = {
        "completed": Orders.Status.COMPLETED,
        "cancelled": Orders.Status.CANCELED,
        "pending": Orders.Status.PENDING,
        "dispute": Orders.Status.DISPUTE,
        # "error": "",
    }
    PAYMENT_METHOD_MAPPING = {
        "any-bank": "card",
        "sbp": "sbp",
        "account-transfer": "bank_account",
    }

    def _id(self) -> str:
        if self.new:
            return self.raw.get("invid", "")
        else:
            return self.raw.get("InvId", "")

    def _operation(self) -> str:
        return self.raw.get("operation", "")

    def _payment_method(self) -> str:
        if self.new:
            if not self.raw.get("sbp") and not self.raw.get("account_transfer") and not self.raw.get("trans_gov"):
                return "card"
            elif self.raw.get("sbp"):
                return "sbp"
            elif self.raw.get("account_transfer"):
                return "bank_account"
            elif self.raw.get("trans_gov"):
                return ""
            return "card"
        else:
            return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("PaymentMethod"), "")

    def _status(self) -> str:
        if self.new:
            return self.STATUS_MAPPING.get(self.raw.get("status"), "")
        else:
            return self.STATUS_MAPPING.get(self.raw.get("Status"), "")

    def _incoming_amount(self) -> float:
        if self.new:
            return self.raw.get("sum", 0.0)  # if not self.raw.get("fact_sum") else self.raw.get("fact_sum", 0.0)
        else:
            return self.raw.get("OutSum", 0.0)  # FactSum

    def _rate(self) -> float:
        return self.raw.get("curs", 0.0)

    def _bank(self) -> str:
        trader_bank = TraderBanks.objects.filter(trader__title="XPayments", code=self.raw.get("bank")).first() if self.raw.get("bank") else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def _requisite_card(self) -> str:
        requisite = self.raw.get("card", {})
        return requisite.get("number", "")

    def _requisite_phone(self) -> str:
        requisite = self.raw.get("card", {})
        return requisite.get("telefon", "")

    def _requisite_bank_account(self) -> str:
        requisite = self.raw.get("card", {})
        return requisite.get("account_number", "")

    def _requisite_fio(self) -> str:
        requisite = self.raw.get("card", {})
        return requisite.get("fio", "")

    def _signature(self) -> str:
        if self.new:
            return self.raw.get("signature", "")
        else:
            return self.raw.get("SignatureValue", "")

    def _validate_signature(self) -> bool:
        if self.new:
            build_sign = ""  # TODO  Добавить вариант для новых заказов
        else:
            build_sign = hashlib.sha256(f"{self.incoming_amount}:{self.id}:{XPAYMENTS_API_KEY}".encode()).hexdigest()
        return build_sign == self.signature
