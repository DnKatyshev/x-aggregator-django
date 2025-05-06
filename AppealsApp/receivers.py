from django.db.models.signals import post_save
from django.dispatch import receiver
from AppealsApp.models import Appeal
import requests
from bot.appeal_notifications import appeal_created_message, appeal_status_changed_message
import asyncio


notification_loop = asyncio.new_event_loop()


def run_async_in_loop(coro):
    asyncio.set_event_loop(notification_loop)
    return notification_loop.run_until_complete(coro)


@receiver(post_save, sender=Appeal)
def appeal_status_handler(sender, instance, created, **kwargs):
    if created:
        instance.order.dispute()
        run_async_in_loop(appeal_created_message(instance))
    elif instance.status == Appeal.Status.APPROVED:
        instance.order.completed()
        run_async_in_loop(appeal_status_changed_message(instance))
    elif instance.status == Appeal.Status.CANCELLED:
        instance.order.canceled()
        run_async_in_loop(appeal_status_changed_message(instance))


@receiver(post_save, sender=Appeal)
def create_callback(created, instance, **kwargs):
    order = instance.order

    if order is None:
        return
    data = {"order_id": order.id, "id": instance.id, "status": instance.status, "sum": instance.sum}
    if order.merchant and order.merchant.callback_appeal:
        requests.post(order.merchant.callback_appeal, data=data)

    if order.trader and order.trader.callback_appeal:
        requests.post(order.merchant.callback_appeal, data=data)
