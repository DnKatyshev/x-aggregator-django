import logging
from datetime import timedelta

import requests
from celery import shared_task
from django.db import transaction
from django.utils import timezone

from FinanceApp.models import Deposit, Orders


logger = logging.getLogger(__name__)

def simulate_tron_deposit_check(wallet_address, expected_amount):
    """
    Симуляция проверки поступления средств.
    В реальной интеграции нужно подключаться к TRON API для проверки транзакций.
    Здесь возвращается True случайным образом для демонстрации.
    """
    import random
    return random.choice([False, False, True])  # шанс получения средств


@shared_task(bind=True)
def check_deposit_task(self, deposit_id):
    try:
        deposit = Deposit.objects.select_related('trader').get(id=deposit_id)

        # Если депозит уже подтверждён, задачу завершить
        if deposit.status:
            return

        # Проверка поступления средств (симуляция)
        funds_arrived = simulate_tron_deposit_check(deposit.target_wallet, deposit.amount)

        if funds_arrived:
            with transaction.atomic():
                deposit.status = True
                deposit.save()
                # Начисление средств на баланс трейдера
                trader = deposit.trader
                trader.balance += deposit.amount
                trader.save()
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
    # Если заявка всё ещё ожидает выполнения и клиент не отреагировал
    if order.status == Orders.Status.PENDING and timezone.now() >= order.created_at + timedelta(minutes=order.merchant_deadline):
        order.canceled()
        logger.info(f"Order canceled: {order.id} - merchant timeout")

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
        response = requests.post(url, json=data, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logger.error(f"Callback to {url} failed: {e}")
    else:
        logger.info(f"Callback successfully sent to {url}")