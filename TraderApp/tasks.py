import logging
import asyncio
import httpx
from django.utils import timezone
from asgiref.sync import sync_to_async
from FinanceApp.models import Deposit
from utils.tron_service import check_wallet_deposit

logger = logging.getLogger(__name__)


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

    if deposit.status == 'paid':
        return

    timeout_time = timezone.now() - timezone.timedelta(hours=1)
    if deposit.created_at < timeout_time:
        await sync_to_async(deposit.delete)()
        logger.info(f"Депозит ID {deposit_id} удалён — истёк таймаут")
        return

    paid = await sync_to_async(check_wallet_deposit)(
        deposit.wallet_address,
        deposit.amount,
        deposit.created_at
    )
    if paid:
        deposit.status = 'paid'
        await sync_to_async(deposit.save)()
        logger.info(f"Депозит ID {deposit_id} отмечен как оплачен")
    else:
        await asyncio.sleep(60)
        await check_deposit_payment(deposit_id)