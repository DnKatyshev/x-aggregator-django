# При таком подходе, как только в коде будет вызван метод order.completed(),
# после сохранения модели сработает order_completed_handler и отправит данные 

import logging
import asyncio

from django.db.models.signals import post_save
from django.dispatch import receiver

from FinanceApp.models import Orders, Deposit
from .tasks import _send_order_callback, _check_deposit_payment

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Orders)
def order_completed_handler(sender, instance, created, **kwargs):
    """
    Сигнал: при переходе заявки в статус COMPLETED отправляем callback трейдеру.
    """
    if not created and instance.status == Orders.Status.COMPLETED:
        trader = instance.trader
        if trader.address_sent:
            data = {
                'id': str(instance.id),
                'status': instance.status,
                'invid': instance.invid,
                'currency': instance.direction.give_away.code,
                'sum': instance.incoming_amount,
                'completed_at': instance.updated_at.isoformat(),
            }
            # fire-and-forget асинхронный HTTP‑callback
            asyncio.create_task(_send_order_callback(trader.address_sent, data))
            logger.info(f"Уведомление трейдеру отправлено, Order ID: {instance.id}")
        else:
            logger.warning(
                f"Не удалось отправить уведомление трейдеру (нет URL), Order ID: {instance.id}"
            )


@receiver(post_save, sender=Deposit)
def on_deposit_created(sender, instance, created, **kwargs):
    """
    Сигнал: при создании нового депозита запускаем асинхронную проверку поступления средств.
    """
    if created:
        asyncio.create_task(_check_deposit_payment(instance.id))
