import hashlib

from FinanceApp.models import Orders


class XPayments:
    id_xp = "512"
    login = "GOATX"
    api_key = "nkAXFTJJy1TtZOJDo0aBMcsDUmvzXOSv"

    def create_order(self, order: Orders) -> dict:
        data = {
            "currency": order.direction.give_away.asset.code,
            "merchant": self.id_xp,
            "invid": str(order.id),
            "sum": int(order.incoming_amount),
            "bank": "any-bank",  # order.direction.give_away.bank.name,    #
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
