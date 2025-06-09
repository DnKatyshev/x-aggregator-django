import logging
from abc import ABC, abstractmethod
from typing import Optional

import httpx
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from django_celery_beat.models import PeriodicTask
import json
from AppealsApp.models import Appeal, File
from TraderApp.integrations.xpayments import XPayments
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.sweets import Sweets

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
            self.logger.warning(f"Error fetching order_id from X-Payments: {check_request.json()}", extra={"start_time": start})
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
            self.logger.warning(f"Appeal already exists in X-Payments: {appeal_request.json()}", extra={"start_time": start})
        else:
            self.logger.warning(f"Error creating appeal in X-Payments: {appeal_request.json()}", extra={"start_time": start})
        return False

    def cancel_appeal(self, appeal: Appeal) -> bool:
        start = timezone.now()
        signature = self.xcreads._signature(f"X-payments.me:{appeal.order.invid}:3iAHPyboIM0r8QPwCAfxrtKOODOfcN3R")
        cancel_request = self._xp_cancel_appeal_request(appeal.service_id, signature)

        if cancel_request.status_code == 200:
            self.logger.info("Successfully cancelled appeal in X-Payments", extra={"start_time": start})
            return True
        else:
            self.logger.warning(f"Error cancelling appeal in X-Payments: {cancel_request.json()}", extra={"start_time": start})
            return False

    def upload_images(self, appeal: Appeal, order_id: str, start: timezone.datetime) -> None:
        appeal_files = File.objects.filter(order=appeal.order)
        for appeal_file in appeal_files:
            image_path = appeal_file.file.path
            if not image_path:
                continue

            with open(image_path, "rb") as f:
                files = {"file": f}
                upload_request = httpx.post(f"https://api.x-payments.me/api/upload-client-receipt/{order_id}", files=files)
                if upload_request.status_code == 201:
                    appeal_file.upload_url = f"https://api.x-payments.me{upload_request.json()['receipt']['path']}"
                    appeal_file.save()
                else:
                    self.logger.warning(f"Error uploading image to X-Payments: {upload_request.json()}", extra={"start_time": start})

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


class CryptopolyIntegrations(IntegrationService):
    """Handles integrations with Cryptopoly payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.cryptopoly_creds = Cryptopoly()
        self.base_url = "https://api.cryptopoly.vip/api/merchant"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        appeal_request = self._create_appeal_request(appeal)
        if appeal_request.status_code == 200:
            self.logger.info("Cryptopoly appeal successfully created", extra={"start_time": start})
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {appeal_request.status_code} - {appeal_request.content}", extra={"start_time": start}
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        """Prepare and send an appeal request to Cryptopoly API."""
        order = appeal.order
        url = f"{self.base_url}/invoices/{str(order.id)}/dispute"
        payload = self._build_appeal_payload(appeal, order)
        appeal_files = self._prepare_appeal_files(appeal)
        headers = {
            "X-Signature": self.cryptopoly_creds._sign("POST", url, ""),
            "x-Identity": self.cryptopoly_creds.api_key,
        }
        files = {
            "dealId": (None, payload["dealId"]),
            "disputeReason": (None, payload["disputeReason"]),
        }

        if "disputeReasonData" in payload:
            for k, v in payload["disputeReasonData"].items():
                files[f"disputeReasonData[{k}]"] = (None, v)
        files.update(appeal_files)
        return httpx.post(url, headers=headers, files=files)

    def _build_appeal_payload(self, appeal: Appeal, order) -> dict:
        """Construct the payload for the appeal request."""
        payload = {"dealId": str(order.invid)}

        if appeal.sum != order.incoming_amount:
            payload["disputeReason"] = "invalid_sum"
            payload["disputeReasonData"] = {"amount": str(appeal.sum)}
        elif appeal.is_repeat_payment:
            payload["disputeReason"] = "invalid_requisites"
        else:
            payload["disputeReason"] = "unknown"

        return payload

    def _prepare_appeal_files(self, appeal: Appeal) -> dict:
        """Prepare file attachments for the appeal if they exist."""
        files = {}
        appeal_file = File.objects.filter(order=appeal.order).last()

        if appeal_file and appeal_file.file:
            try:
                file_handle = open(appeal_file.file.path, "rb")
                files["file"] = (appeal_file.file.name, file_handle)
            except Exception:
                pass
        return files


class SweetsIntegrations(IntegrationService):
    """Handles integrations with Cryptopoly payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.sweets_creds = Sweets()
        self.base_url = "https://api.sweetsfintech.com"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        appeal_request = self._create_appeal_request(appeal)
        if appeal_request.status_code == 200:
            self.logger.info("Cryptopoly appeal successfully created", extra={"start_time": start})
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {appeal_request.status_code} - {appeal_request.content}", extra={"start_time": start}
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        """Prepare and send an appeal request to Sweets API."""
        start = timezone.now()
        order = appeal.order
        platform_id = self._get_platform_id(appeal)
        if platform_id is None:
            self.logger.warning("couldnt find platform id", extra={"start_time": start})
            return
        url = f"{self.base_url}/api/deals/{platform_id}/appeals"
        headers, files = self.sweets_creds._gen_header_and_payload(self._prepare_payload(appeal, order), "Multipart/form-data")
        return httpx.post(url, headers=headers, files=files)

    def _prepare_payload(self, appeal: Appeal) -> dict:
        """Prepare file attachments for the appeal if they exist."""
        files = {}
        appeal_file = File.objects.filter(order=appeal.order).last()

        if appeal_file and appeal_file.file:
            try:
                file_handle = open(appeal_file.file.path, "rb")
                files["photo"] = (appeal_file.file.name, file_handle)
            except Exception:
                pass
        if appeal.sum != appeal.order.incoming_amount:
            files["comment"] = "invalid sum"
        else:
            files["comment"] = ""
        return files

    def _get_platform_id(self, appeal: Appeal):
        task = PeriodicTask.objects.filter(args__contains=f'"{appeal.order.id}"').first()
        if task:
            args = json.loads(task.args)
            url = str(args[1])
            return url[url.find("="), -1]
        else:
            return


XPaymentsIntegration.register("x-payments")
CryptopolyIntegrations.register("cryptopoly")
CryptopolyIntegrations.register("sweetsfintech")