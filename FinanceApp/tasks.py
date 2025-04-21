import logging
import httpx
import re

from datetime import timedelta
from celery import shared_task
from django.utils import timezone

from FinanceApp.models import Orders
from .models import Deposit
from utils.tron_service import check_wallet_deposit


logger = logging.getLogger(__name__)

def is_valid_tron_address(addr: str) -> bool:
    """
    Простая валидация Tron‑адреса через regex.
    Tron‑адреса в Base58 начинаются с 'T' и имеют длину 34 символа.
    """
    return bool(re.match(r'^T[1-9A-HJ-NP-Za-km-z]{33}$', addr))

@shared_task
def check_deposit_payment_for_deposit(deposit_id):
    """
    Задача для проверки пополнения конкретного депозита по его ID.
    Проверяет статус и, если не оплачен, вызывает себя повторно через заданный интервал.
    Если депозит слишком старый, удаляет или помечает его.
    """
    try:
        deposit = Deposit.objects.get(id=deposit_id)
    except Deposit.DoesNotExist:
        return

    # Проверяем валидность адреса — чтобы не сканить час, если он неверный
    if not is_valid_tron_address(deposit.wallet_address):
        deposit.status = 'invalid_address'
        deposit.save(update_fields=['status'])
        print(f"Депозит ID {deposit_id} помечен как неверный адрес: {deposit.wallet_address}")
        return
    
    # Если депозит уже оплачен, задача завершается.
    if deposit.status == 'paid':
        return

    # Проверяем, не истёк ли срок ожидания
    time_threshold = timezone.now() - timezone.timedelta(hours=1)
    if deposit.created_at < time_threshold:
        # Например, удаляем депозит или меняем статус на 'expired'
        # deposit.delete()
        print(f"Депозит ID {deposit_id} превышен срока ожидания.")
        return

    # Проверяем пополнение через Tron.
    funds_arrived = check_wallet_deposit(deposit.wallet_address, deposit.amount, deposit.created_at)
    if funds_arrived:
        deposit.status = True
        deposit.save()
        print(f"Пополнение найдено и статус обновлен для депозита ID: {deposit.id}")
    else:
        # Если пополнения нет, повторно вызываем задачу через 60 секунд.
        check_deposit_payment_for_deposit.apply_async((deposit_id,), countdown=60)

@shared_task(bind=True)
def check_deposit_task(self, deposit_id):
    try:
        deposit = Deposit.objects.select_related('trader').get(id=deposit_id)
        if deposit.status:
            return
        funds_arrived = check_wallet_deposit(deposit.target_wallet, deposit.amount, deposit.created_at)
        if funds_arrived:
            deposit.receive()
        else:
            # Если средства не поступили, повторяем проверку через 3 секунды
            check_deposit_task.apply_async(args=[deposit_id], countdown=3)

    except Deposit.DoesNotExist:
        # Если запись депозита удалена – задача завершается
        return
    except Exception as e:
        # Повтор задачи при возникновении исключения (макс. 5 попыток, можно настроить)
        raise self.retry(exc=e, countdown=3, max_retries=5)


@shared_task
def handle_merchant_timeout(order_id):
    try:
        order = Orders.objects.get(pk=order_id)
    except Orders.DoesNotExist:
        return
    if order.status == Orders.Status.PENDING and timezone.now() >= order.created_at + timedelta(minutes=order.trader_deadline):
        order.canceled()
        logger.info(f"Order canceled: {order.id} - trader timeout")


@shared_task
def handle_trader_timeout(order_id):
    try:
        order = Orders.objects.get(pk=order_id)
    except Orders.DoesNotExist:
        return
    # Если заявка всё ещё в ожидании и общее время истекло
    if order.status == Orders.Status.PENDING and timezone.now() >= order.created_at + timedelta(minutes=order.trader_deadline):
        order.canceled()
        logger.info(f"Order canceled: {order.id} - trader timeout")


@shared_task
def send_order_task(url, data):
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(url, json=data)
            response.raise_for_status()
    except httpx.RequestError as e:
        logger.error(f"Callback to {url} failed: {e}")
    except httpx.HTTPStatusError as e:
        logger.error(f"Callback to {url} returned an error: {e.response.status_code} - {e.response.text}")
    else:
        logger.info(f"Callback successfully sent to {url}")
