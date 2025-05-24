import hashlib

import httpx

from FinanceApp.models import Orders
from TraderApp.models import Trader


class XPayments:
    def __init__(self):
        self.id_xp = "512"
        self.login = "GOATX"
        self.api_key = Trader.objects.get(title="XPayments").api_platform

    def create_order(self, order: Orders) -> dict:
        data = {
            "currency": order.direction.give_away.asset.code,
            "merchant": self.id_xp,
            "invid": str(order.id),
            "sum": int(order.incoming_amount),
            "bank": "sberbank" if order.direction.give_away.bank.name == "sber" else order.direction.give_away.bank.name,    # TODO Временное решение
            "signature": self._signature(f"{self.login}:{int(order.incoming_amount)}:{order.id}:{self.api_key}"),
            "operation": "Пополнение",
        }
        if order.direction.give_away.asset.code != "RUB":
            data["operation"] = "Вывод"
            data["card"] = order.card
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
