import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from AppealsApp.models import Appeal
from bot.tasks import send_appeal_created_message, send_appeal_status_changed_message
from TraderApp.utils import XPayments

from .integrations.callbacks import send_xpayments_create_appeal_callback
from .integrations.utils import xp_cancel_appeal_request

logger = logging.getLogger(__name__)
xcreads = XPayments()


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
        # xpayments appeal creation
        if "x-payments" in order.merchant.callback_appeal:
            send_xpayments_create_appeal_callback(appeal.id)

    elif order.merchant and order.merchant.callback_appeal and instance.status == Appeal.Status.CANCELLED:
        # xpayments appeal creation
        if "x-payments" in order.merchant.callback_appeal:
            cancel_appeal_signature = xcreads._signature(f"{xcreads.login}:{order.invid}:{xcreads.api_key}")
            print(f"{xcreads.login}:{order.invid}:{xcreads.api_key}")
            cancel_appeal_request = xp_cancel_appeal_request(appeal.service_id, cancel_appeal_signature)
            if cancel_appeal_request.status_code == 201:
                logger.info("Успешно отменена апелляция на стороне X-payments", extra={"start_time": start})
            else:
                logger.warning(
                    f"Ошибка при отправке запроса трейдеру X-payments по отмене апелляции: {cancel_appeal_request.json()}",
                    extra={"start_time": start},
                )

    # if order.trader and order.trader.callback_appeal:
    #     requests.post(order.trader.callback_appeal, data=data)
