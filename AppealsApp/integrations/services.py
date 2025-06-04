import logging
from abc import ABC, abstractmethod
from typing import Optional

import httpx
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from AppealsApp.models import Appeal, File
from TraderApp.integrations.xpayments import XPayments

logger = logging.getLogger(__name__)

INTEGRATION_REGISTRY = {}


class IntegrationService(ABC):
    """Abstract base class for integration services."""

    def __init__(self, merchant):
        self.merchant = merchant
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @abstractmethod
    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal in the external service."""
        pass

    @abstractmethod
    def cancel_appeal(self, appeal: Appeal) -> bool:
        """Cancel an appeal in the external service."""
        pass

    @abstractmethod
    def upload_images(self, appeal: Appeal, order_id: str, start: timezone.datetime) -> None:
        """Upload images related to an appeal."""
        pass

    @abstractmethod
    def get_order_id(self, order) -> Optional[str]:
        """Retrieve the external order ID."""
        pass

    @classmethod
    def register(cls, service_name: str):
        """Register the service in the global registry."""
        INTEGRATION_REGISTRY[service_name] = cls


class XPaymentsIntegration(IntegrationService):
    """X-Payments integration service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.xcreads = XPayments()

    def get_order_id(self, order) -> Optional[str]:
        start = timezone.now()
        signature = self.xcreads._signature(f"{self.xcreads.login}:{int(order.incoming_amount)}:{order.invid}:{self.xcreads.api_key}")
        check_request = self._xp_checkstatus_request(self.xcreads.id_xp, order.invid, signature)

        if check_request.status_code == 200:
            return check_request.json()["id"]
        else:
            self.logger.warning(
                f"Error fetching order_id from X-Payments: {check_request.json()}",
                extra={"start_time": start}
            )
            return None

    def create_appeal(self, appeal: Appeal, order) -> bool:
        start = timezone.now()
        order_id = self.get_order_id(order)
        if not order_id:
            return False

        self.upload_images(appeal, order_id, start)
        data = self.xcreads.create_appeal(appeal, order_id)
        signature = self.xcreads._signature(f"{self.xcreads.login}:{order.invid}:{self.xcreads.api_key}")
        appeal_request = self._xp_create_appeal_request(data, signature)

        if appeal_request.status_code == 200:
            appeal.service_id = appeal_request.json()["id"]
            appeal.save()
            self.logger.info("Successfully created appeal in X-Payments", extra={"start_time": start})
            return True
        elif appeal_request.status_code == 406:
            self.logger.warning(
                f"Appeal already exists in X-Payments: {appeal_request.json()}",
                extra={"start_time": start}
            )
        else:
            self.logger.warning(
                f"Error creating appeal in X-Payments: {appeal_request.json()}",
                extra={"start_time": start}
            )
        return False

    def cancel_appeal(self, appeal: Appeal) -> bool:
        start = timezone.now()
        signature = self.xcreads._signature(f"X-payments.me:{appeal.order.invid}:3iAHPyboIM0r8QPwCAfxrtKOODOfcN3R")
        cancel_request = self._xp_cancel_appeal_request(appeal.service_id, signature)

        if cancel_request.status_code == 200:
            self.logger.info("Successfully cancelled appeal in X-Payments", extra={"start_time": start})
            return True
        else:
            self.logger.warning(
                f"Error cancelling appeal in X-Payments: {cancel_request.json()}",
                extra={"start_time": start}
            )
            return False

    def upload_images(self, appeal: Appeal, order_id: str, start: timezone.datetime) -> None:
        appeal_files = File.objects.filter(order=appeal.order)
        for appeal_file in appeal_files:
            image_path = appeal_file.file.path
            if not image_path:
                continue

            with open(image_path, "rb") as f:
                files = {"file": f}
                upload_request = httpx.post(
                    f"https://api.x-payments.me/api/upload-client-receipt/{order_id}",
                    files=files
                )
                if upload_request.status_code == 201:
                    appeal_file.upload_url = f"https://api.x-payments.me{upload_request.json()['receipt']['path']}"
                    appeal_file.save()
                else:
                    self.logger.warning(
                        f"Error uploading image to X-Payments: {upload_request.json()}",
                        extra={"start_time": start}
                    )

    def _xp_checkstatus_request(self, merchant_id: str, invid: str, signature: str) -> httpx.Response:
        url = "https://api.x-payments.me/api/orders/check-status"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        payload = {"merchant": merchant_id, "invid": invid, "signature": str(signature).strip()}
        return httpx.post(url, headers=headers, json=payload)

    def _xp_create_appeal_request(self, payload: dict, signature: str) -> httpx.Response:
        url = "https://api.x-payments.me/api/appeals"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Signature": signature}
        return httpx.post(url, headers=headers, json=payload)

    def _xp_cancel_appeal_request(self, appeal_id: str, signature: str) -> httpx.Response:
        url = f"https://api.x-payments.me/api/appeals/{appeal_id}/cancel"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Signature": signature}
        return httpx.put(url, headers=headers)


XPaymentsIntegration.register("x-payments")