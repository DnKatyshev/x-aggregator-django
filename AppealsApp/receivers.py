from django.db.models.signals import post_save
from django.dispatch import receiver
from AppealsApp.models import Appeal
import requests
from bot.tasks import send_appeal_created_message, send_appeal_status_changed_message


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
    order = instance.order

    if order is None:
        return

    data = {
        "order_id": order.id,
        "id": instance.id,
        "status": instance.status,
        "sum": instance.sum
    }

    if order.merchant and order.merchant.callback_appeal:
        requests.post(order.merchant.callback_appeal, data=data)

    if order.trader and order.trader.callback_appeal:
        requests.post(order.trader.callback_appeal, data=data)
