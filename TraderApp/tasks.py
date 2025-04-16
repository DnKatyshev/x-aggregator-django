import logging
import asyncio

import httpx
from asgiref.sync import sync_to_async
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from FinanceApp.models import Orders, Deposit
from utils.tron_service import check_wallet_deposit

logger = logging.getLogger(__name__)

async def _send_order_callback(url: str, data: dict):
    """
    Асинхронно шлём POST-запрос
    """
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=data, timeout=10)
            resp.raise_for_status()
            logger.info(f"Callback to {url} succeeded, Order ID: {data['id']}")
        except Exception as e:
            logger.error(f"Callback to {url} failed: {e}")


@receiver(post_save, sender=Orders)
async def order_completed_handler(sender, instance, created, **kwargs):
    """
    Асинхронный сигнал: при переходе заявки в статус COMPLETED сразу шлём callback.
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
            # fire-and-forget
            asyncio.create_task(_send_order_callback(trader.address_sent, data))
        else:
            logger.warning(
                f"Не удалось отправить трейдеру уведомление (нет URL), Order ID: {instance.id}"
            )


async def _check_deposit_payment(deposit_id: int):
    """
    Асинхронно проверяем поступление депозита и повторяем каждые 60 секунд,
    пока не придут средства или депозит не истечёт.
    """
    # получаем объект депозита
    try:
        deposit = await sync_to_async(Deposit.objects.get)(id=deposit_id)
    except Deposit.DoesNotExist:
        return

    # уже оплачен?
    if deposit.status == 'paid':
        return

    # истёк ли таймаут (24 часа)?
    threshold = timezone.now() - timezone.timedelta(hours=24)
    if deposit.created_at < threshold:
        await sync_to_async(deposit.delete)()
        logger.info(f"Депозит ID {deposit_id} удалён — время ожидания истекло")
        return

    # проверяем через Tron
    paid = await sync_to_async(check_wallet_deposit)(
    deposit.wallet_address,
    deposit.amount,
    deposit.created_at  # <-- вот это важно: передаём дату создания депозита
)
    if paid:
        deposit.status = 'paid'
        await sync_to_async(deposit.save)()
        logger.info(f"Депозит ID {deposit_id} оплачен и сохранён")
    else:
        # повтор через 60 секунд
        await asyncio.sleep(60)
        await _check_deposit_payment(deposit_id)


@receiver(post_save, sender=Deposit)
async def on_deposit_created(sender, instance, created, **kwargs):
    """
    Асинхронный сигнал: при создании нового депозита запускаем цикл проверки.
    """
    if created:
        asyncio.create_task(_check_deposit_payment(instance.id))
