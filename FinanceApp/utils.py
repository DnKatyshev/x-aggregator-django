import asyncio
import json
import logging
from datetime import timedelta

import httpx
from asgiref.sync import sync_to_async
from celery.worker.control import revoke
from django.utils import timezone

from FinanceApp.models import Deposit, Orders
from FinanceApp.tasks import handle_merchant_timeout, handle_trader_timeout
from utils.tron_service import check_wallet_deposit
from decimal import Decimal, ROUND_DOWN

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
    merchant_result = handle_merchant_timeout.apply_async((order.id,), eta=new_merchant_eta)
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
            resp = await client.post(url, json=json.dumps(data), timeout=10)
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

    paid = await sync_to_async(check_wallet_deposit)(deposit.wallet_address, deposit.amount, deposit.created_at)
    if paid:
        deposit.status = "paid"
        await sync_to_async(deposit.save)()
        logger.info(f"Депозит ID {deposit_id} отмечен как оплачен")
    else:
        await asyncio.sleep(10)
        await check_deposit_payment(deposit_id)


def round4(value):
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(Decimal("0.0001"), rounding=ROUND_DOWN)


def get_ps_id(check_status_url, trader):
    if trader.title == "Sweets":
        return check_status_url.rstrip("/").split("/")[-1]
    elif trader.title == "PandaPay":
        return check_status_url.rsplit("/", 1)[-1]
    return None
