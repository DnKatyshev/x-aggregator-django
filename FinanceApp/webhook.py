from AppealsApp.models import Appeal
from django.core.exceptions import ObjectDoesNotExist
from FinanceApp.models import Trader, Orders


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


class PayupWebhookHandler(BaseWebhookHandler):
    LOOKUP_FIELD = "status"
    EXPECTED_RESULT = "SUCCESS"

    def get_appeal(self, order_id):
        try:
            return Appeal.objects.filter(order__invid=order_id).first(), None
        except ObjectDoesNotExist:
            return None, f"Invalid order ID: {order_id}"

    def _get_order(self, order_id) -> Orders or None:
        try:
            return Orders.objects.filter(id=order_id).first(), None
        except ObjectDoesNotExist:
            return None, f"Invalid order ID: {order_id}"

    def _status_mapping(self, status):
        map = {
            "PENDING": Orders.Status.PENDING,
            "SUCCESS": Orders.Status.COMPLETED,
            "FAILED": Orders.Status.CANCELED,
        }
        return map.get(status)

    def process(self):
        data = self.data.get("data")
        order_id = data.get("id")
        if order_id is None:
            return False, "Missing order ID"
        if len(data.get("disputes")) >= 1:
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

        status = self._status_mapping(data.get("status"))
        match status:
            case Orders.Status.COMPLETED:
                order.completed()
            case Orders.Status.CANCELED:
                order.canceled()
            case _:
                return False, f"Invalid status: {status}"
        return True, f"Payup: Order {order_id} updated to {status}"


WEBHOOK_HANDLERS = {
    "PayUp": PayupWebhookHandler,
}
