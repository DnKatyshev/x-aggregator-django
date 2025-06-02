from AppealsApp.models import Appeal
from django.core.exceptions import ObjectDoesNotExist
from FinanceApp.models import Trader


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

    def process(self):
        is_valid, error = self.validate()
        if is_valid is None:
            return False, error

        order_id = self.data.get("id")
        if order_id is None:
            return False, "Missing order ID"

        appeal, error = self.get_appeal(order_id)
        if appeal is None:
            return False, error or f"No appeal found for order {order_id}"

        appeal.status = Appeal.Status.APPROVED
        appeal.save()
        return True, f"Payup: Appeal for order {order_id} updated to APPROVED"


WEBHOOK_HANDLERS = {
    Trader.objects.filter(name="payup").first(): PayupWebhookHandler,
}
