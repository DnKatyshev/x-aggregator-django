import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from AppealsApp.models import Appeal
from bot.tasks import send_appeal_status_changed_message
from TraderApp.integrations.xpayments import XPayments

from .integrations.services import INTEGRATION_REGISTRY
from .integrations.utils import get_service_name
from FinanceApp.models import Orders

logger = logging.getLogger(__name__)
xcreads = XPayments()


@receiver(post_save, sender=Appeal)
def appeal_status_handler(sender, instance, created, **kwargs):
    if created and instance.order.status != Orders.Status.DISPUTE:
        instance.order.dispute()
    elif not created and instance.status == Appeal.Status.PENDING:
        instance.order.dispute()
    elif instance.status == Appeal.Status.APPROVED:
        instance.order.completed()
    elif instance.status == Appeal.Status.CANCELLED:
        instance.order.canceled()
    logger.info("Calling send_appeal_status_changed_message for appeal %s", instance.id)
    send_appeal_status_changed_message.delay(instance.id)


@receiver(post_save, sender=Appeal)
def send_merchant_callback(sender, instance: Appeal, created: bool, **kwargs):
    try:
        start = timezone.now()
        order = instance.order
        if order is None or not order.merchant or not order.merchant.callback_appeal:
            return

        merchant_service_name = get_service_name(order.merchant.callback_appeal)
        merchant_integration_class = INTEGRATION_REGISTRY.get(merchant_service_name)
        if not merchant_integration_class:
            logger.warning(f"No integration found for service: {merchant_service_name}", extra={"start_time": start})
            return

        merchant_integration = merchant_integration_class(order.merchant)

        if created:
            merchant_integration.create_appeal(instance, order)
        elif instance.status == Appeal.Status.CANCELLED:
            merchant_integration.cancel_appeal(instance)
    except Exception as e:
        logger.exception(f"Error in send_merchant_callback: {e}")


@receiver(post_save, sender=Appeal)
def send_trader_callback(sender, instance: Appeal, created: bool, **kwargs):
    try:
        start = timezone.now()
        order = instance.order
        if order is None or not order.trader or not order.trader.callback_appeal:
            return

        # Payment system callback
        ps_service_name = get_service_name(order.trader.callback_appeal)
        ps_integration_class = INTEGRATION_REGISTRY.get(ps_service_name)
        if not ps_integration_class:
            logger.warning(f"No integration found for service: {ps_service_name}", extra={"start_time": start})
            return

        ps_integration = ps_integration_class(order.merchant)

        if created:
            ps_integration.create_appeal(instance, order)
        elif instance.status == Appeal.Status.CANCELLED:
            ps_integration.cancel_appeal(instance)
    except Exception as e:
        logger.exception(f"Error in send_trader_callback: {e}")
