import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from FinanceApp.models import Owner

from .models import BalanceOperation, Deposit, Orders
from .tasks import check_deposit_payment_for_deposit, send_order_task
from .utils import round4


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
    if not created:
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
            send_order_task.delay(merchant.callback_order, data)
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


@receiver(post_save, sender=Orders)
def balance_operations(sender, instance, created, **kwargs):
    order = instance
    if order.status == Orders.Status.PENDING and not created:
        return
    if order.status == Orders.Status.COMPLETED and order.balance_operations.filter(type=BalanceOperation.Type.TRADER_REWARD).exists():
        return
    if order.status == Orders.Status.CANCELED and order.balance_operations.filter(type=BalanceOperation.Type.FROZEN_BALANCE_REFUND).exists():
        return

    trader = order.trader
    merchant = order.merchant
    owner = Owner.objects.first()
    total_trader_deduction = order.outgoing_amount + order.commission
    operations_map = {
        Orders.Status.COMPLETED: [
            {
                "type": BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.frozen_balance),
                "amount_after": round4(trader.frozen_balance - total_trader_deduction),
            },
            {
                "type": BalanceOperation.Type.TRADER_REWARD,
                "user": trader.user_account,
                "sum": round4(order.commission_trader),
                "amount_before": round4(trader.balance),
                "amount_after": round4(trader.balance + order.commission_trader),
            },
            {
                "type": BalanceOperation.Type.MERCHANT_DEPOSIT,
                "user": merchant.user_account,
                "sum": round4(order.outgoing_amount),
                "amount_before": round4(merchant.balance),
                "amount_after": round4(merchant.balance + order.outgoing_amount),
            },
            *(
                [
                    {
                        "type": BalanceOperation.Type.OWNER_REWARD,
                        "user": owner.user_account,
                        "sum": round4(order.commission_owner),
                        "amount_before": round4(owner.balance),
                        "amount_after": round4(owner.balance + order.commission_owner),
                    }
                ]
                if owner
                else []
            ),
        ],
        Orders.Status.CANCELED: [
            {
                "type": BalanceOperation.Type.FROZEN_BALANCE_REFUND,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.frozen_balance),
                "amount_after": round4(trader.frozen_balance - total_trader_deduction),
            },
            {
                "type": BalanceOperation.Type.TRADER_DEPOSIT,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.balance),
                "amount_after": round4(trader.balance + total_trader_deduction),
            },
        ],
        Orders.Status.PENDING: [
            {
                "type": BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.balance),
                "amount_after": round4(trader.balance - total_trader_deduction),
            },
            {
                "type": BalanceOperation.Type.BALANCE_FREEZE,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.frozen_balance),
                "amount_after": round4(trader.frozen_balance + total_trader_deduction),
            },
        ],
        Orders.Status.DISPUTE: [
            {
                "type": BalanceOperation.Type.TRADER_BALANCE_WITHDRAW,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.balance),
                "amount_after": round4(trader.balance - total_trader_deduction),
            },
            {
                "type": BalanceOperation.Type.BALANCE_FREEZE,
                "user": trader.user_account,
                "sum": round4(total_trader_deduction),
                "amount_before": round4(trader.frozen_balance),
                "amount_after": round4(trader.frozen_balance + total_trader_deduction),
            },
        ],
    }
    operation_objects = [BalanceOperation(order=order, **operation_data) for operation_data in operations_map.get(order.status, [])]
    if operation_objects:
        BalanceOperation.objects.bulk_create(operation_objects)
