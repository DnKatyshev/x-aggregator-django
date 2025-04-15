from datetime import timedelta

from celery.worker.control import revoke

from FinanceApp.models import Orders
from FinanceApp.tasks import handle_merchant_timeout, handle_trader_timeout


def order_deadlines(order: Orders):
    """
    Запланировать задачи для заказа на основании значений merchant_deadline и trader_deadline.

    Отменяются ранее запланированные задачи и создаются новые с вычисленным временем исполнения (eta),
    равным order.created_at + соответствующее количество минут.
    """
    new_merchant_eta = order.created_at + timedelta(minutes=order.merchant_deadline)
    if order.merchant_task_id:
        revoke(order.merchant_task_id, terminate=False)
    merchant_result = handle_merchant_timeout.apply_async((order.id,), eta=new_merchant_eta)
    order.merchant_task_id = merchant_result.id
    new_trader_eta = order.created_at + timedelta(minutes=order.trader_deadline)
    if order.trader_task_id:
        revoke(order.trader_task_id, terminate=False)
    trader_result = handle_trader_timeout.apply_async((order.id,), eta=new_trader_eta)
    order.trader_task_id = trader_result.id
    order.save(update_fields=['merchant_task_id', 'trader_task_id'])
