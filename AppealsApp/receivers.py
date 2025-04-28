from django.db.models.signals import post_save
from django.dispatch import receiver
from AppealsApp.models import Appeal
import requests


@receiver(post_save, sender=Appeal)
def create_event_goal_created(created, instance, **kwargs):
    if created:
        instance.order.dispute()
    if instance.status == Appeal.Status.APPROVED:
        instance.order.completed()
    elif instance.status == Appeal.Status.CANCELLED:
        instance.order.canceled()


@receiver(post_save, sender=Appeal)
def create_callback(created, instance, **kwargs):
    order = instance.order

    if order is None:
        return
    data = {"order_id": order.id, "id": instance.id, "status": instance.status, "sum": instance.sum}
    if order.merchant and order.merchant.callback_appeal:
        requests.post(order.merchant.callback_appeal, data=data)

    # if order.trader and order.trader.callback_appeal:
    #     requests.post(order.merchant.callback_appeal, data=data)
