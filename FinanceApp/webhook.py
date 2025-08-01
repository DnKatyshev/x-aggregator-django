import hashlib

from django.core.exceptions import ObjectDoesNotExist

from AppealsApp.models import Appeal
from FinanceApp.models import Orders, Trader


class BaseWebhookHandler:
    LOOKUP_FIELD = None
    EXPECTED_RESULT = None

    def __init__(self, data):
        self.data = data

    def validate(self):
        """Validate that required fields exist and match expected values."""
        if self.LOOKUP_FIELD not in self.data:
            return False, f"Missing required field: {self.LOOKUP_FIELD}"
        if self.data[self.LOOKUP_FIELD] != self.EXPECTED_RESULT:
            return False, f"Invalid {self.LOOKUP_FIELD}: {self.data[self.LOOKUP_FIELD]}"
        return True, None

    def process(self):
        """Base process method to be overridden by specific services."""
        is_valid, error = self.validate()
        if is_valid is None:
            return False, error
        return True, "processed successfully"

    def _get_order(self, order_id) -> tuple[Orders or None, str or None]:
        try:
            return Orders.objects.filter(id=order_id).first(), None
        except ObjectDoesNotExist:
            return None, f"Invalid order ID: {order_id}"


class PayupWebhookHandler(BaseWebhookHandler):
    LOOKUP_FIELD = "status"
    EXPECTED_RESULT = "SUCCESS"

    def get_appeal(self, order_id):
        try:
            return Appeal.objects.filter(order__invid=order_id).first(), None
        except ObjectDoesNotExist:
            return None, f"Invalid order ID: {order_id}"

    def _status_mapping(self, status):
        map = {
            "PENDING": Orders.Status.PENDING,
            "SUCCESS": Orders.Status.COMPLETED,
            "FAILED": Orders.Status.CANCELED,
        }
        return map.get(status)

    def verify(self, request, order: Orders):
        # TODO Нужна проверка валидации по валидным ip адресам 37.252.19.8, 37.252.19.40 и 37.252.19.67.
        return True

    def process(self):
        data = self.data.get("data")
        order_id = data.get("custom_order_id")
        if order_id is None:
            return False, "Missing order ID"
        if data.get("disputes"):
            is_valid, error = self.validate()
            if is_valid is None:
                return False, error
            appeal, error = self.get_appeal(order_id)
            if appeal is None:
                return False, error or f"No appeal found for order {order_id}"
            appeal.status = Appeal.Status.APPROVED
            appeal.save()
            return True, f"Payup: Appeal for order {order_id} updated to APPROVED"

        order, error = self._get_order(order_id)
        if order is None:
            return False, error or f"Order {order_id} not found"

        appeal = order.appeals.filter(status=Appeal.Status.PENDING).last()
        match status := self._status_mapping(data.get("status")):
            case Orders.Status.COMPLETED:
                if order.status != Orders.Status.COMPLETED:
                    if appeal:
                        appeal.status = Appeal.Status.APPROVED
                        appeal.save()
                    else:
                        order.completed()
            case Orders.Status.CANCELED:
                if order.status != Orders.Status.CANCELED:
                    if appeal:
                        appeal.status = Appeal.Status.CANCELLED
                        appeal.save()
                    else:
                        order.canceled()
            case _:
                return False, f"Invalid status: {status}"
        return True, f"Payup: Order {order_id} updated to {status}"


class CryptopolyWebhookHandler(BaseWebhookHandler):
    LOOKUP_FIELD = "status"

    def _status_mapping(self, status):
        map = {
            "new": None,
            "transfer_waiting": Orders.Status.PENDING,
            "transfer_confirmed": None,
            "completed": Orders.Status.COMPLETED,
            "canceled": Orders.Status.CANCELED,
            "dispute": Orders.Status.DISPUTE,
        }
        return map.get(status)

    def verify(self, request, order: Orders):
        headers = request.headers
        notification_token = headers.get("X-Notification-Token")
        token_sign = f"{order.incoming_amount}:{order.id}:{order.trader.user_account.api_key}"
        control_hash = hashlib.sha256(token_sign.encode()).hexdigest()
        if notification_token != control_hash:
            return False
        return True

    def process(self):
        invoice = self.data.get("invoice")
        deal = invoice.get("deal")
        order_id = invoice.get("internalId")
        if order_id is None:
            return False, "Missing order ID"
        order, error = self._get_order(order_id)
        appeal = Appeal.objects.filter(order=order).last()
        if order is None:
            return False, error or f"Order {order_id} not found"
        appeal = order.appeals.filter(status=Appeal.Status.PENDING).last()
        match status := self._status_mapping(deal.get("status")):
            case Orders.Status.COMPLETED:
                if order.status != Orders.Status.COMPLETED:
                    if appeal:
                        appeal.status = Appeal.Status.APPROVED
                        appeal.save()
                    else:
                        order.completed()
            case Orders.Status.CANCELED:
                if order.status != Orders.Status.CANCELED:
                    if appeal:
                        appeal.status = Appeal.Status.CANCELLED
                        appeal.save()
                    else:
                        order.canceled()
            case Orders.Status.DISPUTE:
                if order.status != Orders.Status.DISPUTE:
                    pass
                    # order.dispute()
            case _:
                return False, f"Invalid status: {status}"
        return True, f"Cryptopoly: Order {order_id} updated to {status}"


class GoldenPayWebhookHandler(BaseWebhookHandler):
    LOOKUP_FIELD = "status"

    def _status_mapping(self, status):
        map = {
            "verify": None,
            "pending": Orders.Status.PENDING,
            "confirmed": Orders.Status.COMPLETED,
            "caceled": Orders.Status.CANCELED,
            "dispute": Orders.Status.DISPUTE,
        }
        return map.get(status)

    def verify(self, request, order: Orders):
        return True

    def process(self):
        order_id = self.data.get("id")
        if order_id is None:
            return False, "Missing order ID"
        order, error = self._get_order(order_id)
        # appeal = Appeal.objects.filter(order=order).last()
        if order is None:
            return False, error or f"Order {order_id} not found"
        appeal = order.appeals.filter(status=Appeal.Status.PENDING).last()
        match status := self._status_mapping(self.data.get("status")):
            case Orders.Status.COMPLETED:
                if order.status != Orders.Status.COMPLETED:
                    if appeal:
                        appeal.status = Appeal.Status.APPROVED
                        appeal.save()
                    else:
                        order.completed()
            case Orders.Status.CANCELED:
                if order.status != Orders.Status.CANCELED:
                    if appeal:
                        appeal.status = Appeal.Status.CANCELLED
                        appeal.save()
                    else:
                        order.canceled()
            case Orders.Status.DISPUTE:
                if order.status != Orders.Status.DISPUTE:
                    pass
                    # order.dispute()
            case _:
                return False, f"Invalid status: {status}"
        return True, f"GoldenPay: Order {order_id} updated to {status}"


WEBHOOK_HANDLERS = {
    "PayUp": PayupWebhookHandler,
    "Cryptopoly": CryptopolyWebhookHandler,
    "GoldenPay": GoldenPayWebhookHandler,
}
