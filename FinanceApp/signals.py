import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Orders, Deposit
from .tasks import send_order_task, check_deposit_payment_for_deposit

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Orders)
def order_created_handler(sender, instance, created, **kwargs):
    # Проверяем, что заявка новая, статус "pending", есть URL
    if created and instance.status == Orders.Status.PENDING:
        trader = instance.trader
        if trader.address_sent:
            data = {
                'id': str(instance.id),
                'status': instance.status,
                'invid': instance.invid,
                'currency': instance.direction.give_away.code,
                'sum': instance.incoming_amount,
                'created_at': instance.created_at.isoformat(),
            }
            send_order_task.delay(trader.address_sent, data)
        else:
            logger.warning('Не возможно отправить заявку трейдеру, нет URL')


@receiver(post_save, sender=Deposit)
def on_deposit_created(sender, instance, created, **kwargs):
    # Если дипозит новый, то запускаем задачу проверки поступления средств
    if created:
        check_deposit_payment_for_deposit.delay(instance.id)