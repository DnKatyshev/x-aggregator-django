from django.db.models.signals import post_save
from django.dispatch import receiver
from AppealsApp.models import Appeal
from bot.tasks import send_appeal_created_message, send_appeal_status_changed_message
from .integrations.utils import checkstatus_request, upload_images, create_appeal_request
from TraderApp.utils import XPayments
import logging
from django.utils import timezone

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Appeal)
def appeal_status_handler(sender, instance, created, **kwargs):
    if created:
        instance.order.dispute()
        send_appeal_created_message.delay(instance.id)
    elif instance.status == Appeal.Status.APPROVED:
        instance.order.completed()
        send_appeal_status_changed_message.delay(instance.id)
    elif instance.status == Appeal.Status.CANCELLED:
        instance.order.canceled()
        send_appeal_status_changed_message.delay(instance.id)


@receiver(post_save, sender=Appeal)
def send_callback(sender, instance, created, **kwargs):
    start = timezone.now()
    order = instance.order
    appeal = instance
    if order is None:
        return

    if order.merchant and order.merchant.callback_appeal and created:
        if "x-payments" in order.merchant.callback_appeal:
            # get order id
            xcreads = XPayments()
            get_order_id_signature = xcreads._signature(f"{xcreads.login}:{int(appeal.order.incoming_amount)}:{appeal.order.invid}:{xcreads.api_key}")
            check_request = checkstatus_request(xcreads.id_xp, appeal.order.invid, get_order_id_signature)
            if check_request.status_code == 200:
                order_id = check_request.json()["id"]
            else:
                logger.warning(
                    f"Ошибка при отправке запроса трейдеру X-payments по получние order_id: {check_request.json()}", extra={"start_time": start}
                )
                return
            upload_images(appeal.id, order_id, start)
            data = xcreads.create_appeal(appeal, order_id)
            appeal_request = create_appeal_request(data, xcreads._signature(f"{xcreads.login}:{appeal.order.invid}:{xcreads.api_key}"))
            if appeal_request.status_code == 200:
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

    # if order.trader and order.trader.callback_appeal:
    #     requests.post(order.trader.callback_appeal, data=data)
