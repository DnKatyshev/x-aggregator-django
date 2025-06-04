import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from AppealsApp.models import Appeal
from TraderApp.integrations.xpayments import XPayments
from bot.tasks import send_appeal_created_message, send_appeal_status_changed_message
from .integrations.utils import get_service_name
from .integrations.services import INTEGRATION_REGISTRY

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
def send_callback(sender, instance: Appeal, created: bool, **kwargs):
    start = timezone.now()
    order = instance.order
    if order is None or not order.merchant or not order.merchant.callback_appeal:
        return

    service_name = get_service_name(order.merchant.callback_appeal)
    integration_class = INTEGRATION_REGISTRY.get(service_name)
    if not integration_class:
        logger.warning(f"No integration found for service: {service_name}", extra={"start_time": start})
        return

    integration = integration_class(order.merchant)

    if created:
        integration.create_appeal(instance, order)
    elif instance.status == Appeal.Status.CANCELLED:
        integration.cancel_appeal(instance)

    # if order.trader and order.trader.callback_appeal:
    #     requests.post(order.trader.callback_appeal, data=data)
