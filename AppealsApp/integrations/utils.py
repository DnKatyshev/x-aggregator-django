import httpx
from AppealsApp.models import Appeal
import logging

logger = logging.getLogger(__name__)


def checkstatus_request(merchant_id, invid, signature):
    url = "https://api.x-payments.me/api/orders/check-status"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {
        "merchant": merchant_id,
        "invid": invid,
        "signature": str(signature).strip(),
    }
    response = httpx.post(url, headers=headers, json=payload)
    return response


def upload_images(appeal_id, order_id, start):
    url = f"https://api.x-payments.me/api/upload-client-receipt/{order_id}"
    appeal = Appeal.objects.filter(id=appeal_id).first()
    if appeal is None:
        return
    appeal_files = appeal.files.all()

    for appeal_file in appeal_files:
        files = {}
        image_path = appeal_file.file.path
        if image_path:
            files["file"] = open(image_path, "rb")

        upload_request = httpx.post(url, files=files)
        if upload_request.status_code == 201:
            appeal_file.upload_url = f"https://api.x-payments.me{upload_request.json()['receipt']['path']}"
            appeal_file.save()
        else:
            logger.warning(
                f"Ошибка при отправке запроса трейдеру X-payments при загрузке изображения: {upload_request.json()}", extra={"start_time": start}
            )


def create_appeal_request(payload, signature):
    url = "https://api.x-payments.me/api/appeals"
    headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Signature": signature}
    response = httpx.post(url, headers=headers, json=payload)
    return response
