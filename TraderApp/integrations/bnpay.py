import hashlib
import hmac
import logging
from django.utils import timezone

from TraderApp.integrations.basic import DataMap
from TraderApp.integrations.registry import register_datamap, register_trader
from config.settings import BNPAY_API_KEY, BNPAY_SECRET
from FinanceApp.models import Orders
from TraderApp.models import TraderBanks

logger = logging.getLogger(__name__)


@register_trader("BNPay")
class BNPay:
    def __init__(self, api_key=BNPAY_API_KEY, secret_key=BNPAY_SECRET):
        self.url = "https://bnpay.world"
        self.api_key = api_key
        self.secret_key = secret_key
        self.shop_id = "2c4332b2-79c7-4bbb-814f-d641e5c59366"

    def create_order(self, order: Orders, way: str):
        uri = "/api/v1/s2s/invoices/set/"
        data = {
            "amount": int(order.incoming_amount),
            "pair": f"{order.direction.symbol.right.code}-{order.direction.symbol.left.code}",  # "USDT-RUB",
            "redirect_url": "https://goatx.me",
            "shop": self.shop_id,
            "bank": 0,
            "use_sbp": True if way == "sbp" else False,
            "use_wire": True if way == "bank_account" else False,
            "operation_id": str(order.id),
            "client_id": str(order.merchant.id),
            "client_type": 2,
        }
        headers = self._signature()
        return headers, data

    def _signature(self) -> dict:
        nonce = int(timezone.now().timestamp() * 1000)
        message = self.api_key + str(nonce)
        signature = hmac.new(self.secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
        headers = {
            "APIKEY": self.api_key,
            "NONCE": str(nonce),
            "SIGNATURE": signature,
            "Content-Type": "application/json",
        }
        return headers

    def get_banks(self):
        return [
            (1, "Сбербанк"),
            (2, "Райффайзенбанк"),
            (3, "АЛЬФА-БАНК"),
            (5, "Газпромбанк"),
            (6, "МОСКОВСКИЙ КРЕДИТНЫЙ БАНК"),
            (8, "РОСБАНК"),
            (10, "БАНК УРАЛСИБ"),
            (12, "Т-Банк"),
            (13, "АК БАРС БАНК"),
            (14, "Банк Синара"),
            (15, "Промсвязьбанк"),
            (16, "РНКБ Банк"),
            (17, "ОТП Банк"),
            (18, "Банк Русский Стандарт"),
            (19, "Банк ВТБ"),
            (21, "Россельхозбанк"),
            (22, "Яндекс Банк"),
            (24, "Банк Левобережный"),
            (25, "Банк Солидарность"),
            (27, "Ингосстрах Банк"),
            (28, "Совкомбанк"),
            (29, "АБ РОССИЯ"),
            (30, "Озон Банк (Ozon)"),
            (31, "Долинск"),
            (32, "МТС-Банк"),
            (34, "Цифра банк"),
            (36, "КБ ЮНИСТРИМ"),
            (37, "Банк ЗЕНИТ"),
            (39, "БАНК СНГБ"),
            (40, "Банк ВБРР"),
            (41, "КБ УБРиР"),
            (42, "Банк ДОМ.РФ"),
            (43, "КБЭР Банк Казани"),
            (44, "КБ Кубань Кредит"),
            (45, "Банк Санкт-Петербург"),
            (46, "МТС-Деньги (ЭКСИ-Банк)"),
            (47, "БКС Банк"),
            (48, "ББР Банк"),
            (49, "АКБ ФОРА-БАНК"),
            (50, "ЧЕЛЯБИНВЕСТБАНК"),
            (51, "Транскапиталбанк"),
            (53, "Ренессанс Банк (Ренессанс Кредит)"),
            (54, "Банк НОВИКОМ (НОВИКОМБАНК)"),
            (55, "Почта Банк"),
            (56, "Дальневосточный банк"),
            (57, "КБ Центр-инвест"),
            (59, "Авито Кошелек (Платежный конструктор)"),
            (60, "Азиатско-Тихоокеанский Банк"),
            (61, "Банк Акцепт"),
            (62, "Норвик Банк"),
            (63, "Модульбанк"),
            (67, "АКБ Абсолют Банк"),
            (69, "СКБ Приморья Примсоцбанк"),
            (70, "АКБ Приморье"),
            (71, "АКИБАНК"),
            (72, "ГЕНБАНК"),
            (73, "ЦМРБанк"),
            (74, "Банк ИПБ"),
            (75, "Банк ФИНАМ"),
            (76, "Банк Национальный стандарт"),
            (77, "Кредит Европа Банк"),
            (78, "Банк Екатеринбург"),
            (79, "Вайлдбериз банк"),
            (80, "НКО Юмани"),
            (81, "Свой Банк"),
            (82, "Мир Привилегий"),
            (83, "Монета"),
            (84, "Банк Точка"),
            (85, "Черноморский банк развития и реконструкции"),
            (86, "КБ РостФинанс"),
        ]


@register_datamap("BNPay")
class BNPayDataMap(DataMap):
    STATUS_MAPPING = {
        1: Orders.Status.PENDING,
        2: Orders.Status.PENDING,
        3: Orders.Status.PENDING,
        4: Orders.Status.COMPLETED,
        5: Orders.Status.CANCELED,
        6: Orders.Status.CANCELED,
        7: "",
        8: "",
        9: "",
    }
    """
        “Created” - выплата создана. Промежуточный статус.
        “Waiting for trader” - выплата ожидает принятия в работу трейдером. Промежуточный статус.
        “Waiting for payment” - выплата ожидает оплаты. Промежуточный статус.
        “Waiting for payment confirmation” - выплата ожидает подтверждения оплаты. Промежуточный статус.
        “Paid” - выплата успешно оплачена. Финальный статус.
        “Timeout” - время на оплату выплаты истекло. Финальный статус.
        “Canceled” - выплата отменена. Финальный статус.
        “Reverted” - откат выплаты после рассмотрения аппеляции по ней. Финальный статус.
        
        CREATED = 1 # инвойс создан, реквизиты оплаты не выбраны покупателем
        WAITING_FOR_PAYMENT = 2 # покупатель выбрал способ оплаты, ожидание оплаты от покупателя
        WAITING_FOR_PAYMENT_CONFIRMATION = 3 # ожидание подтверждения оплаты трейдером
        PAID = 4 # инвойс успешно завершен
        TIMEOUT = 5 # время покупателя на оплату истекло, инвойс не отмечен как оплаченный
        CANCELLED = 6 # инвойс отменен
        INCORRECT AMOUNT = 7 # изменена сумма сделки
        RESTORED = 8 # сделка восстановлена
        REVERTED = 9 # выполнен откат сделки из PAID

    """

    def _id(self) -> str:
        return self.raw.get("operation_id", "")

    def _payment_method(self) -> str:
        if not self.raw.get("is_sbp") and not self.raw.get("is_wire") and not self.raw.get("is_tpay") and not self.raw.get("is_spay"):
            return "card"
        elif self.raw.get("is_sbp"):
            return "sbp"
        elif self.raw.get("is_wire"):
            return ""  # "bank_account"
        elif self.raw.get("is_tpay"):
            return ""
        elif self.raw.get("is_spay"):
            return ""
        return "card"

    def _status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("state"), "")

    def _incoming_amount(self) -> float:
        return self.raw.get("amount", 0.0)

    def _rate(self) -> float:
        return self.raw.get("price", 0.0)

    def _bank(self) -> str:
        bank = self.raw.get("bank", {})
        trader_bank = TraderBanks.objects.filter(trader__title="BNPay", code=bank.get("id")).first() if bank else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def _requisite_card(self) -> str:
        return self.raw.get("card_number", "")

    def _requisite_phone(self) -> str:
        return self.raw.get("phone_number", "")

    def _requisite_bank_account(self) -> str:
        return self.raw.get("bank_account", "")

    def _requisite_fio(self) -> str:
        return self.raw.get("requisite", "")

    def _signature(self) -> str:
        headers = self.raw.get("headers", {})
        return headers.get("SIGNATURE", "").lower()

    def timestamp(self) -> str:
        headers = self.raw.get("headers", {})
        return headers.get("NONCE", "")

    def validate_signature(self) -> bool:
        message = BNPAY_API_KEY + self.timestamp()
        build_sign = hmac.new(BNPAY_SECRET.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
        logger.info(f'build_sign: "{message}" - {build_sign}, signature: {self.signature}')
        return build_sign == self.signature
