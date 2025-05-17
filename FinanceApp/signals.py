import asyncio
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Orders, Deposit
from .tasks import send_order_task, check_deposit_payment_for_deposit
from .utils import send_order_callback

logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


@receiver(post_save, sender=Orders)
def order_created_handler(sender, instance, created, **kwargs):
    txn_logger.info(f"Update order: {instance.id} - {instance.status}", extra={"merchant": instance.merchant.id})
    # Проверяем, что заявка новая, статус "pending", есть URL
    if created and instance.status == Orders.Status.PENDING:
        trader = instance.trader
        if trader.title in [
            "XPayments",
        ]:
            return
        if trader.address_sent:
            data = {
                "id": str(instance.id),
                "status": instance.status,
                "currency": instance.direction.give_away.code,
                "sum": instance.incoming_amount,
                "created_at": instance.created_at.isoformat(),
            }
            send_order_task.delay(trader.address_sent, data)
        else:
            logger.warning(f"Не возможно отправить заявку трейдеру {trader.title}, нет URL")
    # Проверяем, что заявка завершенная, статус "confirmed"
    if not created and instance.status == Orders.Status.COMPLETED:
        merchant = instance.merchant
        if merchant.callback_order:
            data = {
                "id": str(instance.id),
                "status": instance.status,
                "invid": instance.invid,
                "currency": instance.direction.give_away.code,
                "sum": instance.incoming_amount,
                "completed_at": instance.updated_at.isoformat(),
            }
            asyncio.create_task(send_order_callback(merchant.callback_order, data))
            logger.info(f"Уведомление отправлено {merchant.title}, Order ID: {instance.id}")
        else:
            logger.warning(f"Не удалось отправить уведомление, у {merchant.title} нет URL, Order ID: {instance.id}")


@receiver(post_save, sender=Deposit)
def on_deposit_created(sender, instance, created, **kwargs):
    if created:
        """
        Сигнал: при создании нового депозита запускаем асинхронную проверку поступления средств.
        """
        check_deposit_payment_for_deposit.delay(instance.id)
