import hashlib
import httpx

from AppealsApp.models import Appeal, File
from FinanceApp.models import Orders
from config.settings import XPAYMENTS_API_KEY, ENV_TYPE


class XPayments:
    def __init__(self, api_key=XPAYMENTS_API_KEY):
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
