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
    При переходе заявки в статус COMPLETED отправляем callback трейдеру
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
            asyncio.create_task(_send_order_callback(trader.address_sent, data))
        else:
            logger.warning(
                f"Не удалось отправить уведомление (нет URL), Order ID: {instance.id}"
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

    # истёк ли таймаут?
    threshold = timezone.now() - timezone.timedelta(hours=1)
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
    if created:
        asyncio.create_task(_check_deposit_payment(instance.id))


# === НОВАЯ ФУНКЦИЯ ДЛЯ ПРОВЕРКИ СТАТУСА ОТ ТРЕЙДЕРА ===

async def _check_order_status(order_id: int):
    """
    Асинхронно проверяем статус заявки у трейдера и обновляем статус в базе.
    """
    try:
        order = await sync_to_async(Orders.objects.get)(id=order_id)
    except Orders.DoesNotExist:
        return

    # таймаут ожидания: 1 час от момента запуска
    deadline = timezone.now() + timezone.timedelta(hours=1)
    while timezone.now() < deadline:
        trader = order.trader
        if not trader.address_received:
            logger.warning(f"Нет URL для получения статуса от трейдера, Order ID: {order_id}")
            return

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    trader.address_received,
                    params={"id": str(order_id)},
                    timeout=10
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.error(f"Ошибка при запросе статуса у трейдера: {e}")
        else:
            if data.get("status") == Orders.Status.COMPLETED:
                order.status = Orders.Status.COMPLETED
                await sync_to_async(order.save)()
                logger.info(f"Заявка ID {order_id} подтверждена трейдером и обновлена")
                return

        # ждём 60 секунд до следующей попытки
        await asyncio.sleep(60)

    logger.info(f"Таймаут ожидания подтверждения от трейдера, Order ID: {order_id}")
