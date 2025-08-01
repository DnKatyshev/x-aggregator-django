import json
import logging
import re
from datetime import timedelta

import httpx
from celery import shared_task
from django.utils import timezone
from django_celery_beat.models import IntervalSchedule, PeriodicTask

from AppealsApp.models import Appeal
from FinanceApp.models import Orders
from TraderApp.integrations import ORDER_DATA, REQUEST_DATA
from utils.tron_service import check_wallet_deposit

from .models import Deposit

logger = logging.getLogger(__name__)


def is_valid_tron_address(addr: str) -> bool:
    """
    Простая валидация Tron‑адреса через regex.
    Tron‑адреса в Base58 начинаются с 'T' и имеют длину 34 символа.
    """
    return bool(re.match(r"^T[1-9A-HJ-NP-Za-km-z]{33}$", addr))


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
        deposit.status = "invalid_address"
        deposit.save(update_fields=["status"])
        print(f"Депозит ID {deposit_id} помечен как неверный адрес: {deposit.wallet_address}")
        return

    # Если депозит уже оплачен, задача завершается.
    if deposit.status == "paid":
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
        deposit = Deposit.objects.select_related("trader").get(id=deposit_id)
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
def send_order_task(url, data, headers=None):
    if not headers:
        headers = {"Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                url,
                json=data,
                headers=headers,
            )
            response.raise_for_status()
    except httpx.RequestError as e:
        logger.error(f"Callback to {url} request: {data} - {headers}")
        logger.error(f"Callback to {url} failed: {e}")
    except httpx.HTTPStatusError as e:
        logger.error(f"Callback to {url} request: {data} - {headers}")
        logger.error(f"Callback to {url} returned an error: {e.response.status_code} - {e.response.text}")
    else:
        logger.error(f"Callback to {url} request: {data} - {headers}")
        logger.info(f"Callback successfully sent to {url} - body: {response.text} - status: {response.status_code} ")


def run_check_status(order: Orders):
    if not order.check_status_url:
        return
    task_name = f"check_order_status_{order.id!s}"

    schedule, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.MINUTES)
    pt, created = PeriodicTask.objects.get_or_create(
        name=task_name,
        defaults={
            "task": "FinanceApp.tasks.check_status",
            "args": json.dumps([str(order.id), order.check_status_url]),
            "interval": schedule,
            "start_time": timezone.now(),
            "enabled": True,
        },
    )
    if not created:
        if not pt.enabled:
            pt.enabled = True
            pt.start_time = timezone.now()
            pt.args = json.dumps([str(order.id), order.check_status_url])
            pt.save(update_fields=["enabled", "start_time", "args"])


@shared_task(bind=True, name="FinanceApp.tasks.check_status")
def check_status(self, order_id, url: str) -> None:
    try:
        order = Orders.objects.get(id=order_id)
    except Orders.DoesNotExist:
        pt = PeriodicTask.objects.get(name=f"check_order_status_{order_id}")
        pt.enabled = False
        pt.expires = timezone.now()
        pt.save()
        logger.warning(f"Order {order_id} не найден.")
        return

    if order.status in [Orders.Status.COMPLETED, Orders.Status.CANCELED]:
        pt = PeriodicTask.objects.get(name=f"check_order_status_{order_id}")
        pt.enabled = False
        pt.expires = timezone.now()
        pt.save()
        logger.info(f"Order {order_id} уже в финальном статусе ({order.status}). Отключаю таск.")
        return
    try:
        if order.trader.title in REQUEST_DATA:
            trader_data = REQUEST_DATA[order.trader.title]  # TODO стоит расмотреть на сколько этот вариант универсален
            response = trader_data().check_order(order)
        else:
            response = httpx.get(url, timeout=5, follow_redirects=True)
            response.raise_for_status()
    except httpx.RequestError as exc:
        logger.error(f"[Order {order.id}] Сетевая ошибка {exc!r}. Повтор в следующую итерацию.")
        return
    except httpx.HTTPStatusError as exc:
        logger.error(f"[Order {order.id}] HTTP-код {exc.response.status_code} от {url!r}.")
        return
    try:
        data = response.json()
    except json.JSONDecodeError:
        logger.error(f"[Order {order.id}] Некорректный JSON: {response.text!r}")
        return
    trader_handler = ORDER_DATA.get(order.trader.title)
    trader_data = trader_handler(data)
    if trader_data.status() == Orders.Status.COMPLETED:
        if order.appeals.filter(status=Appeal.Status.PENDING).exists():
            appeal = order.appeals.filter(status=Appeal.Status.PENDING).last()
            appeal.status = Appeal.Status.APPROVED
            appeal.save()
        else:
            order.completed()
        pt = PeriodicTask.objects.get(name=f"check_order_status_{order_id}")
        pt.enabled = False
        pt.expires = timezone.now()
        pt.save()
        logger.info(f"Order {order_id} завершен статус ({trader_data.status()}). Отключаю таск.")
    elif trader_data.status() == Orders.Status.CANCELED:
        if order.appeals.filter(status=Appeal.Status.PENDING).exists():
            appeal = order.appeals.filter(status=Appeal.Status.PENDING).last()
            appeal.status = Appeal.Status.CANCELLED
            appeal.save()
        else:
            order.canceled()
        pt = PeriodicTask.objects.get(name=f"check_order_status_{order_id}")
        pt.enabled = False
        pt.expires = timezone.now()
        pt.save()
        logger.info(f"Order {order_id} завершен статус ({trader_data.status()}). Отключаю таск.")
    else:
        logger.info(f"Order {order_id} статус ({trader_data.status()}).")
        return
