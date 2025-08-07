import hashlib
import json
import logging

import httpx

from TraderApp.integrations.basic import DataMap
from TraderApp.integrations.registry import register_datamap, register_trader
from config.settings import SWEETS_API_KEY
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks


logger = logging.getLogger(__name__)


@register_trader("Sweets")
class Sweets:
    PAYMENT_METHOD_MAPPING = {
        "card": "c2c",
        "sbp": "sbp",
    }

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

    def create_order(self, order: Orders, way: str):
        payload = {
            "amount": order.incoming_amount,
            "type_pay": self.PAYMENT_METHOD_MAPPING.get(way),
            "deal_id": str(order.id),
            "client_id": str(order.merchant.id),
        }
        return self._gen_header_and_payload(payload=payload)

    def get_banks(self):
        return [
            "InfinBank",
            "Дортрансбанк",
            "Банк ДОМ.РФ",
            "Ак Барс Банк",
            "Ozon Банк",
            "Абсолют Банк",
            "Национальный стандарт",
            "ПСКБ",
            "Россельхозбанк",
            "Агророс",
            "Урал ФД",
            "Солидарность",
            "Финам",
            "Дальневосточный банк",
            "Севергазбанк",
            "Венец",
            "Монета",
            "ЕНПЛАТ",
            "ТКБ",
            "Томскпромстройбанк",
            "Кошелек Авито",
            "Челябинвестбанк",
            "Совкомбанк",
            "Енергобанк",
            "Хоум Банк",
            "Международный банк Таджикистана",
            "Металлинвестбанк",
            "Уралсиб",
            "Енисейский объединенный банк",
            "Кубань Кредит",
            "Фора-Банк",
            "Реалист банк",
            "ББР Банк",
            "Локо-Банк",
            "Центр-инвест",
            "Ингосстрах Банк",
            "Росбанк",
            "Примсоцбанк",
            "ЮMoney",
            "Хлынов Банк",
            "Вологжанин",
            "Зенит",
            "Приморье",
            "Синара Банк",
            "Новикомбанк",
            "Цифра банк",
            "Азиатско-Тихоокеанский Банк",
            "Кузнецкбизнесбанк",
            "АБ Россия",
            "Долинск Банк",
            "Свой Банк",
            "Банк Авангард",
            "Вайлдберриз Банк",
            "Почта Банк",
            "Генбанк",
            "Банк Санкт-Петербург",
            "Банк Акцепт",
            "БКС Банк",
            "Цупис",
            "Юнистрим",
            "Кредит Европа Банк",
            "Ренессанс Банк",
            "Московский кредитный банк",
            "МТС Деньги",
            "РНКБ",
            "УБРиР",
            "МТС Банк",
            "Банк Левобережный",
            "ОТП Банк",
            "Райффайзен Банк",
            "Альфа-Банк",
            "Яндекс Банк",
            "Газпромбанк",
            "Банк Русский Стандарт",
            "ВТБ",
            "Т-Банк",
            "ПСБ",
            "Сбербанк",
        ]


@register_datamap("Sweets")
class SweetsDataMap(DataMap):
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

    def _id(self) -> str:
        return self.raw.get("deal_id", "")

    def _payment_method(self) -> str:
        return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("type_pay"), "")

    def _status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("status"), "")

    def _incoming_amount(self) -> float:
        return self.raw.get("amount_rub", 0.0)

    def _outgoing_amount(self) -> float:
        return self.raw.get("amount_usdt", 0.0)

    def _rate(self) -> float:
        return self.raw.get("exchange_rate", 0.0)

    def _bank(self) -> str:
        trader_bank = TraderBanks.objects.filter(trader__title="Sweets", code=self.raw.get("bank")).first() if self.raw.get("bank") else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def _requisite_card(self) -> str:
        return self.raw.get("bank_details", "") if self.payment_method() == "card" else ""

    def _requisite_phone(self) -> str:
        return self.raw.get("bank_details", "") if self.payment_method() == "sbp" else ""

    def _requisite_fio(self) -> str:
        return self.raw.get("full_name", "")

    def _status_url(self) -> str:
        return self.raw.get("result_url", "")

    def _signature(self) -> str:
        return self.raw.get("signature", "")

    def validate_signature(self) -> bool:
        if self.new:
            build_sign = ""  # TODO  Добавить вариант для новых заказов
        else:
            build_sign = hashlib.sha256(f"{self.incoming_amount()}:{self.id()}:{SWEETS_API_KEY}".encode()).hexdigest()
        return build_sign == self.signature
