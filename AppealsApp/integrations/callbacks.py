from TraderApp.utils import XPayments
import logging
from django.utils import timezone
from .utils import xp_checkstatus_request, xp_upload_images, xp_create_appeal_request, xp_cancel_appeal_request
from AppealsApp.models import Appeal
logger = logging.getLogger(__name__)
xcreads = XPayments()


def send_xpayments_create_appeal_callback(appeal_id):
    appeal = Appeal.objects.filter(id=appeal_id).first()
    if appeal is None:
        return
    start = timezone.now()
    order = appeal.order
    get_order_id_signature = xcreads._signature(f"{xcreads.login}:{int(order.incoming_amount)}:{order.invid}:{xcreads.api_key}")
    check_request = xp_checkstatus_request(xcreads.id_xp, order.invid, get_order_id_signature)
    if check_request.status_code == 200:
        order_id = check_request.json()["id"]
    else:
        logger.warning(
            f"Ошибка при отправке запроса трейдеру X-payments по получние order_id: {check_request.json()}", extra={"start_time": start}
        )
        return
    xp_upload_images(appeal.id, order_id, start)
    data = xcreads.create_appeal(appeal, order_id)
    appeal_request = xp_create_appeal_request(data, xcreads._signature(f"{xcreads.login}:{order.invid}:{xcreads.api_key}"))
    if appeal_request.status_code == 200:
        appeal.service_id = appeal_request.json()['id']
        appeal.save()
        logger.info("Успешно создана апелляция на стороне X-payments", extra={"start_time": start})
    elif appeal_request.status_code == 406:
        logger.warning(
            f"Ошибка при отправке запроса трейдеру X-payments по cозданию апелляции: {appeal_request.json()}, аппеляция уже сущевствует",
            extra={"start_time": start},
        )
    else:
        logger.warning(
            f"Ошибка при отправке запроса трейдеру X-payments по cозданию апелляции: {appeal_request.json()}", extra={"start_time": start}
        )