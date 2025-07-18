import logging
from abc import ABC, abstractmethod
import hmac
import httpx
from django.utils import timezone
from django_celery_beat.models import PeriodicTask
import json
import mimetypes

from AppealsApp.models import Appeal, File
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.sweets import Sweets
from TraderApp.integrations.xpayments import XPayments
from TraderApp.integrations.fireex import Fireex
from TraderApp.integrations.goldenpay import GoldenPay
from TraderApp.integrations.pandapay import PandaPay
from TraderApp.integrations.bnpay import BNPay
from TraderApp.integrations.payup import PayUp
from AppealsApp.utils import encode_file_to_data_uri
from django.conf import settings
import hashlib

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

    def get_order_id(self, order) -> str | None:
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


class CryptopolyIntegration(IntegrationService):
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
        url = f"{self.base_url}/invoices/{order.id!s}/dispute"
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

    def cancel_appeal(self, appeal: Appeal):
        return


class SweetsIntegration(IntegrationService):
    """Handles integrations with Sweets payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.sweets_creds = Sweets()
        self.base_url = "https://api.sweetsfintech.com"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        appeal_request = self._create_appeal_request(appeal)
        if appeal_request.status_code == 200:
            self.logger.info("Sweets appeal successfully created", extra={"start_time": start})
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {appeal_request.status_code} - {appeal_request.content}", extra={"start_time": start}
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        """Prepare and send an appeal request to Sweets API."""
        url = f"{self.base_url}/v1/deals/{appeal.order.id}/appeals/"
        headers = {"Authorization": f"Bearer {self.sweets_creds.api_key}"}
        data = self._prepare_data(appeal)
        files = self._prepare_files(appeal)
        return httpx.post(url, headers=headers, files=files, data=data)

    def _prepare_files(self, appeal: Appeal) -> dict:
        """Prepare file attachments for the appeal if they exist."""
        files = {}
        appeal_file = File.objects.filter(order=appeal.order).last()

        if appeal_file and appeal_file.file:
            try:
                file_handle = open(appeal_file.file.path, "rb")
                files["photo"] = (appeal_file.file.name, file_handle)
            except Exception:
                pass
        return files

    def _prepare_data(self, appeal: Appeal) -> dict:
        return {"comment": "invalid sum" if appeal.sum != appeal.order.incoming_amount else ""}

    def cancel_appeal(self, appeal: Appeal):
        return


class GoldenPayIntegration(IntegrationService):
    """Handles integrations with Goldenpay payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.goldenpay_creds = GoldenPay()
        self.base_url = "https://api.way2pay.su"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        appeal_request = self._create_appeal_request(appeal)
        if appeal_request.status_code == 201:
            self.logger.info("Goldenpay appeal successfully created", extra={"start_time": start})
            return True
        elif appeal_request.status_code == 200:
            self.logger.info("Goldenpay deal already confirmed", extra={"start_time": start})
            appeal.status = Appeal.Status.APPROVED
            appeal.save()
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {appeal_request.status_code} - {appeal_request.content}", extra={"start_time": start}
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        """Prepare and send an appeal request to Goldenpay API."""
        url = f"{self.base_url}/api/merchant/appeal/"
        headers = {"Authorization": f"{self.goldenpay_creds.api_key}"}
        data = self._prepare_data(appeal)
        return httpx.post(url, headers=headers, data=data)

    def _prepare_data(self, appeal: Appeal) -> dict:
        return {
            "id": str(appeal.order.id),
            "file_link": self._get_file_link(appeal),
            "amount": f"{float(appeal.sum)}",
            "webhook": "",
        }

    def _get_file_link(self, appeal):
        file = File.objects.filter(order=appeal.order).last()
        if file is None:
            return ""
        return f"{settings.BASE_URL}{file.file.url}"

    def cancel_appeal(self, appeal: Appeal):
        return


class PandaPayIntegration(IntegrationService):
    """Handles integrations with Pandapay payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.pandapay_creds = PandaPay()
        self.base_url = "https://api.pandapay24.com"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        if order.appeals.count() == 1:
            create_appeal_request = self._create_appeal_request(appeal)
            if create_appeal_request.status_code == 201:
                self.logger.info("Pandapay appeal successfully created", extra={"start_time": start})
                appeal.service_id = create_appeal_request.json()["uuid"]
                appeal.save()
                return True
            else:
                self.logger.warning(
                    f"Something went wrong while creating appeal: {create_appeal_request.status_code} - {create_appeal_request.content}",
                    extra={"start_time": start},
                )
                return False
        elif order.appeals.count() > 1:
            last_appeal = order.appeals.all().order_by("-created_at")[1]
            if last_appeal is None:
                return

            reopen_appeal_request = self._reopen_appeal_request(appeal, str(last_appeal.id))
            if reopen_appeal_request.status_code == 200:
                self.logger.info("Pandapay appeal successfully reopened", extra={"start_time": start})
                return True
            else:
                self.logger.warning(
                    f"Something went wrong while creating appeal: {reopen_appeal_request.status_code} - {reopen_appeal_request.content}",
                    extra={"start_time": start},
                )
                return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        url = f"{self.base_url}/disputes"
        headers, _ = self.pandapay_creds._gen_header_and_payload({}, "multipart/form-data")
        headers["X-Signature"] = self._sign("disputes")
        headers.pop("Content-Type", None)
        return httpx.post(url, headers=headers, data=self._get_data(appeal), files=self._get_files(appeal))

    def _reopen_appeal_request(self, appeal: Appeal, appeal_uuid) -> httpx.Response:
        url = f"{self.base_url}/disputes/{appeal_uuid}/reopen"
        headers, _ = self.pandapay_creds._gen_header_and_payload({}, "multipart/form-data")
        headers["X-Signature"] = self._sign(f"disputes/{appeal_uuid}/reopen")
        headers.pop("Content-Type", None)
        return httpx.post(url, headers=headers, data=self._get_reopen_data(appeal), files=self._get_files(appeal))

    def _get_data(self, appeal):
        data = {
            "order_id": self._get_order_id(appeal),
            "reason": self._get_reason(appeal),
        }
        if data["reason"] == "amount_mismatch":
            data["amount"] = str(appeal.sum)
        return data

    def _get_reopen_data(self, appeal: Appeal) -> dict:
        return {
            "order_id": self._get_order_id(appeal),
        }

    def _sign(self, path) -> tuple[str, str]:
        timestamp = str(int(timezone.now().timestamp()))
        message = f"{timestamp}/{path}"
        logger.info(message)
        signature = hmac.new(key=self.pandapay_creds.secret.encode("utf-8"), msg=message.encode("utf-8"), digestmod=hashlib.sha256).hexdigest()
        return signature

    def _get_files(self, appeal):
        appeal_files = File.objects.filter(order=appeal.order).order_by("-created_datetime")[:5]
        files = []
        self.logger.info(f"appeal files: {appeal_files}")

        for appeal_file in appeal_files:
            if not appeal_file.file:
                continue
            try:
                path = appeal_file.file.path
                mime_type, _ = mimetypes.guess_type(path)
                files.append(("evidence", (appeal_file.file.name, open(path, "rb"), mime_type)))
            except Exception as e:
                self.logger.warning(f"Skipping file {appeal_file.file.name}: {e}")
                continue

        return files

    def _get_order_id(self, appeal):
        periodic_task = PeriodicTask.objects.filter(name=f"check_order_status_{appeal.order.id}").first()
        if periodic_task is None:
            return
        args = json.loads(periodic_task.args)
        url = args[1]
        return url.rsplit("/", 1)[-1]

    def _get_reason(self, appeal):
        if appeal.sum != appeal.order.incoming_amount:
            return "amount_mismatch"
        else:
            return "payment_made"

    def cancel_appeal(self, appeal: Appeal):
        return


class FireexIntegration(IntegrationService):
    """Fireex integration service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.fireex_creds = Fireex()

    def get_order_id(self, order) -> str | None:
        start = timezone.now()
        signature = self.fireex_creds._signature(f"{self.fireex_creds.login}:{int(order.incoming_amount)}:{order.invid}:{self.fireex_creds.api_key}")
        check_request = self._fireex_checkstatus_request(self.fireex_creds.id_xp, order.invid, signature)
        if check_request.status_code == 200:
            return check_request.json()["id"]
        else:
            self.logger.warning(f"Error fetching order_id from Fireex: {check_request.json()}", extra={"start_time": start})
            return None

    def create_appeal(self, appeal: Appeal, order) -> bool:
        start = timezone.now()
        order_id = self.get_order_id(order)
        if not order_id:
            print("no order id")
            return False

        self.upload_images(appeal, order_id, start)
        data = self.fireex_creds.create_appeal(appeal, order_id)
        signature = self.fireex_creds._signature(f"{self.fireex_creds.login}:{order.invid}:{self.fireex_creds.api_key}")
        appeal_request = self._fireex_create_appeal_request(data, signature)

        if appeal_request.status_code == 200:
            appeal.service_id = appeal_request.json()["id"]
            appeal.save()
            self.logger.info("Successfully created appeal in Fireex", extra={"start_time": start})
            return True
        elif appeal_request.status_code == 406:
            self.logger.warning(f"Appeal already exists in Fireex: {appeal_request.json()}", extra={"start_time": start})
        else:
            self.logger.warning(f"Error creating appeal in Fireex: {appeal_request.json()}", extra={"start_time": start})
        return False

    def cancel_appeal(self, appeal: Appeal) -> bool:
        start = timezone.now()
        signature = self.fireex_creds._signature(f"{self.fireex_creds.login}:{appeal.order.invid}:{self.fireex_creds.api_key}")
        cancel_request = self._fireex_cancel_appeal_request(appeal.service_id, signature)

        if cancel_request.status_code == 200:
            self.logger.info("Successfully cancelled appeal in Fireex", extra={"start_time": start})
            return True
        else:
            self.logger.warning(f"Error cancelling appeal in Fireex: {cancel_request.json()}", extra={"start_time": start})
            return False

    def upload_images(self, appeal: Appeal, order_id: str, start: timezone.datetime) -> None:
        appeal_files = File.objects.filter(order=appeal.order)
        for appeal_file in appeal_files:
            image_path = appeal_file.file.path
            if not image_path:
                continue

            with open(image_path, "rb") as f:
                files = {"file": f}
                upload_request = httpx.post(f"https://api.fireex.online/api/upload-client-receipt/{order_id}", files=files)
                if upload_request.status_code == 201:
                    appeal_file.upload_url = f"https://api.fireex.online{upload_request.json()['receipt']['path']}"
                    appeal_file.save()
                else:
                    self.logger.warning(f"Error uploading image to Fireex: {upload_request.json()}", extra={"start_time": start})

    def _fireex_checkstatus_request(self, merchant_id: str, invid: str, signature: str) -> httpx.Response:
        url = "https://api.fireex.online/api/orders/check-status"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        payload = {"merchant": merchant_id, "invid": invid, "signature": str(signature).strip()}
        return httpx.post(url, headers=headers, json=payload)

    def _fireex_create_appeal_request(self, payload: dict, signature: str) -> httpx.Response:
        url = "https://api.fireex.online/api/appeals"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Signature": signature}
        return httpx.post(url, headers=headers, json=payload)

    def _fireex_cancel_appeal_request(self, appeal_id: str, signature: str) -> httpx.Response:
        url = f"https://api.fireex.online/api/appeals/{appeal_id}/cancel"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Signature": signature}
        return httpx.put(url, headers=headers)


class PayUpIntegration(IntegrationService):
    """Handles integrations with PayUp payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.payup_creds = PayUp()
        self.base_url = "https://api.payup.ws"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        create_appeal_request = self._create_appeal_request(appeal)
        if create_appeal_request.status_code == 202:
            self.logger.info("Payup appeal successfully created", extra={"start_time": start})
            appeal.service_id = create_appeal_request.json()["id"]
            appeal.save()
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {create_appeal_request.status_code} - {create_appeal_request.content}",
                extra={"start_time": start},
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        url = f"{self.base_url}/payin/{appeal.order.ps_id}/disput"
        headers, _ = self.payup_creds._gen_header_and_payload({}, "multipart/form-data")
        headers.pop("Content-Type", None)
        return httpx.post(url, headers=headers, data=self._get_data(appeal), files=self._get_files(appeal))

    def _get_data(self, appeal: Appeal):
        data = {
            "amount": int(appeal.sum),
        }
        if appeal.reason == Appeal.Reason.CHANGED_AMOUNT:
            data["message"] = "неверная сумма"
        elif appeal.reason == Appeal.Reason.REPEAT_PAYMENT:
            data["message"] = "повторный платеж на старые реквизиты"
        return data

    def _get_files(self, appeal: Appeal):
        appeal_files = File.objects.filter(order=appeal.order).order_by("-created_datetime")[:5]
        files = []
        self.logger.info(f"appeal files: {appeal_files}")

        for appeal_file in appeal_files:
            if not appeal_file.file:
                continue
            try:
                path = appeal_file.file.path
                mime_type, _ = mimetypes.guess_type(path)
                files.append(("files", (appeal_file.file.name, open(path, "rb"), mime_type)))
            except Exception as e:
                self.logger.warning(f"Skipping file {appeal_file.file.name}: {e}")
                continue

        return files

    def _get_order_id(self, appeal: Appeal):
        periodic_task = PeriodicTask.objects.filter(name=f"check_order_status_{appeal.order.id}").first()
        if periodic_task is None:
            return
        args = json.loads(periodic_task.args)
        url = args[1]
        return url.rsplit("/", 1)[-1]

    def cancel_appeal(self, appeal: Appeal):
        return


class BnPayIntegration(IntegrationService):
    """Handles integrations with Goldenpay payment service."""

    def __init__(self, merchant):
        super().__init__(merchant)
        self.bnpay_creds = BNPay()
        self.base_url = "https://bnpay.world"

    def create_appeal(self, appeal: Appeal, order) -> bool:
        """Create an appeal for a disputed order."""
        start = timezone.now()
        appeal_request = self._create_appeal_request(appeal)
        if appeal_request.status_code == 201:
            self.logger.info("BNpay appeal successfully created", extra={"start_time": start})
            return True
        elif appeal_request.status_code == 200:
            self.logger.info("BNpay deal already confirmed", extra={"start_time": start})
            appeal.status = Appeal.Status.APPROVED
            appeal.save()
            return True
        else:
            self.logger.warning(
                f"Something went wrong while creating appeal: {appeal_request.status_code} - {appeal_request.content}", extra={"start_time": start}
            )
            return False

    def _create_appeal_request(self, appeal: Appeal) -> httpx.Response:
        """Prepare and send an appeal request to BNpay API."""
        url = f"{self.base_url}/api/v1/s2s/invoice/{appeal.order.ps_id}/appeal/"
        data = self._prepare_data(appeal)
        print(data)
        headers = self.bnpay_creds._signature()
        return httpx.post(url, headers=headers, json=data)

    def _prepare_data(self, appeal: Appeal) -> dict:
        data = {"reason": self._get_reason(appeal), "appeal_text": f"сумма - {appeal.sum}", "appeal_attachment": self._get_attachment(appeal)}
        if data["reason"] == 99:
            data["appeal_text"] += ", повторый платеж по старым реквизитам"
        elif data["reason"] is None:
            data.pop("reason")
        return data

    def _get_reason(self, appeal: Appeal):
        reason = None
        if appeal.reason == Appeal.Reason.SAME_AMOUNT:
            reason = 1
        if appeal.sum < appeal.order.incoming_amount:
            reason = 6
        elif appeal.sum > appeal.order.incoming_amount:
            reason = 2
        if appeal.reason == Appeal.Reason.REPEAT_PAYMENT:
            reason = 99
        return reason

    def _get_attachment(self, appeal: Appeal):
        file = appeal.order.files.last()
        if not file:
            return None
        return encode_file_to_data_uri(file.file)

    def cancel_appeal(self, appeal: Appeal):
        return


XPaymentsIntegration.register("x-payments")
CryptopolyIntegration.register("cryptopoly")
SweetsIntegration.register("sweetsfintech")
GoldenPayIntegration.register("way2pay")
PandaPayIntegration.register("pandapay")
FireexIntegration.register("fireex")
PayUpIntegration.register("payup")
BnPayIntegration.register("bnpay")
