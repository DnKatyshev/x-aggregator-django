import asyncio
import logging
import httpx
from datetime import timedelta

from asgiref.sync import sync_to_async
from celery.worker.control import revoke
from django.utils import timezone

from FinanceApp.models import Orders, Deposit
from FinanceApp.tasks import handle_merchant_timeout, handle_trader_timeout
from utils.tron_service import check_wallet_deposit

logger = logging.getLogger(__name__)


def order_deadlines(order: Orders):
    """
    Запланировать задачи для заказа на основании значений merchant_deadline и trader_deadline.

    Отменяются ранее запланированные задачи и создаются новые с вычисленным временем исполнения (eta),
    равным order.created_at + соответствующее количество минут.
    """
    new_merchant_eta = order.created_at + timedelta(minutes=order.merchant_deadline)
    if order.merchant_task_id:
        revoke(order.merchant_task_id, terminate=False)
    merchant_result = handle_merchant_timeout.apply_async(
        (order.id,), eta=new_merchant_eta
    )
    order.merchant_task_id = merchant_result.id
    new_trader_eta = order.created_at + timedelta(minutes=order.trader_deadline)
    if order.trader_task_id:
        revoke(order.trader_task_id, terminate=False)
    trader_result = handle_trader_timeout.apply_async((order.id,), eta=new_trader_eta)
    order.trader_task_id = trader_result.id
    order.save(update_fields=["merchant_task_id", "trader_task_id"])


async def send_order_callback(url: str, data: dict):
    """
    Асинхронно шлём POST-запрос мерчанту о завершении сделки
    """
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=data, timeout=10)
            resp.raise_for_status()
            logger.info(f"Callback to {url} succeeded, Order ID: {data['id']}")
        except Exception as e:
            logger.error(f"Callback to {url} failed: {e}")


async def check_deposit_payment(deposit_id: int):
    """
    Периодически проверяем поступление депозита
    """
    try:
        deposit = await sync_to_async(Deposit.objects.get)(id=deposit_id)
    except Deposit.DoesNotExist:
        return

    if deposit.status == "paid":
        return

    timeout_time = timezone.now() - timezone.timedelta(hours=1)
    if deposit.created_at < timeout_time:
        await sync_to_async(deposit.delete)()
        logger.info(f"Депозит ID {deposit_id} удалён — истёк таймаут")
        return

    paid = await sync_to_async(check_wallet_deposit)(
        deposit.wallet_address, deposit.amount, deposit.created_at
    )
    if paid:
        deposit.status = "paid"
        await sync_to_async(deposit.save)()
        logger.info(f"Депозит ID {deposit_id} отмечен как оплачен")
    else:
        await asyncio.sleep(10)
        await check_deposit_payment(deposit_id)


async def check_order_status(order_id: int):
    """
    Проверяет статус заявки у трейдера в течение часа.
    Если статус confirmed — сохраняет его в модель Orders.
    """
    try:
        order = await Orders.objects.aget(id=order_id)
    except Orders.DoesNotExist:
        logger.warning(f"Order ID {order_id} не найден")
        return

    timeout_time = timezone.now() + timezone.timedelta(hours=1)

    while timezone.now() < timeout_time:
        await asyncio.sleep(15)  # Пауза между попытками

        trader_url = order.trader.address_received

        if not trader_url:
            logger.warning(f"У трейдера нет address_received для заявки {order_id}")
            return

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    trader_url, params={"order_id": str(order.id)}, timeout=10
                )
                resp.raise_for_status()
                data = resp.json()

                if data.get("status") == Orders.Status.COMPLETED:
                    order.status = Orders.Status.COMPLETED
                    await sync_to_async(order.save)()
                    logger.info(f"Order ID {order_id} завершён")
                    return
        except Exception as e:
            logger.error(f"Ошибка при получении статуса заявки {order_id}: {e}")

    logger.warning(f"Order ID {order_id} не получил статус confirmed в течение часа")
