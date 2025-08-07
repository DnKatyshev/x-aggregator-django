import hashlib
import logging
import httpx

from AppealsApp.models import Appeal, File
from TraderApp.integrations.basic import DataMap
from TraderApp.integrations.registry import register_trader, register_datamap
from config.settings import FIREEX_API_KEY, ENV_TYPE
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks

logger = logging.getLogger(__name__)


@register_trader("Fireex")

class Fireex:
    PAYMENT_METHOD_MAPPING = {
        "card": "any-bank",
        "sbp": "sbp",
        "bank_account": "account-transfer",
        # "": "transgov",
        # "": "b2c",
        # "": "b2c_qr",
    }

    def __init__(self, api_key=FIREEX_API_KEY):
        self.id_xp = "648" if ENV_TYPE != "development" else "98"
        self.login = "GoatX" if ENV_TYPE != "development" else "GoatX"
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
        response = httpx.get("https://api.fireex.online/api/banks")
        return response.json()

    def check_order(self, order: Orders):
        data = {
            "merchant": self.id_xp,
            "invid": str(order.id),
            "signature": self._signature(f"{self.login}:{int(order.incoming_amount)}:{order.id}:{self.api_key}"),
        }
        response = httpx.post("https://api.fireex.online/api/orders/check-status", json=data)
        return response


@register_datamap("Fireex")
class FireexDataMap(DataMap):
    STATUS_MAPPING = {
        "completed": Orders.Status.COMPLETED,
        "cancelled": Orders.Status.CANCELED,
        "pending": Orders.Status.PENDING,
        "dispute": Orders.Status.DISPUTE,
        # "error": "",
        # "processing": "",
        # "pre-completed": "",
        # "pre-cancelled": "",
    }
    """
    -   `pending` - ожидается оплата клиентом
    -   `processing` - ожидается подтверждение трейдера
    -   `completed` - ордер завершен успешно
    -   `pre-completed` - клиент перевел средства, проверка доступности средств
    -   `cancelled` - ордер был отменен
    -   `pre-cancelled` - ордер отменен, ожидается апелляция по ордеру, средства трейдера заморожены
    """
    PAYMENT_METHOD_MAPPING = {
        "any-bank": "card",
        "sbp": "sbp",
        "account-transfer": "bank_account",
        "transgov": "",
        "b2c": "",
        "b2c_qr": "",
    }
    """
        1. **sbp** - перевод через СБП по номеру телефона реквизита
        2. **transgov** - перевод в другую страну с указанием страны перевода, банка и данных реквизита
        3. **account-transfer** - перевод по номеру счета реквизита
        4. **any-bank** - перевод на номер карты любого из доступных банков. Данный платежный метод доступен всегда, когда есть активные реквизиты для перевода по номеру карты
        5. **b2c** - перевод на реквизиты счета юридического лица
        6. **b2c_qr** - перевод на счет юридического лица через QR-код/ссылку на сервис НСПК для перевода по СБП
    """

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
            return self.raw.get("sum", 0.0)
        else:
            return self.raw.get("OutSum", 0.0)  # FactSum использовать когда будем принимать измененые суммы

    def _rate(self) -> float:
        return self.raw.get("curs", 0.0)

    def _bank(self) -> str:
        trader_bank = TraderBanks.objects.filter(trader__title="Fireex", code=self.raw.get("bank")).first() if self.raw.get("bank") else []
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
        return self.raw.get("signature", "") if self.new else self.raw.get("SignatureValue", "")

    def validate_signature(self) -> bool:
        if self.new:
            build_sign = ""  # TODO  Добавить вариант для новых заказов
        else:
            build_sign = hashlib.sha256(f"{self.incoming_amount()}:{self.id()}:{FIREEX_API_KEY}".encode()).hexdigest()
        logger.info(f'build_sign: "{self.incoming_amount()}:{self.id()}:{FIREEX_API_KEY}" - {build_sign}, signature: {self.signature()}')
        return build_sign == self.signature
