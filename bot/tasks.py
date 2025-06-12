import asyncio

from asgiref.sync import sync_to_async
from celery import shared_task

from AppealsApp.models import Appeal
from bot.main import bot


@shared_task(bind=True)
def send_appeal_created_message(self, appeal_id):
    asyncio.run(_send_appeal_created_message(appeal_id))


@shared_task(bind=True)
def send_appeal_status_changed_message(self, appeal_id):
    asyncio.run(_send_appeal_status_changed_message(appeal_id))


@sync_to_async
def get_appeal_and_groups(appeal_id):
    appeal = Appeal.objects.select_related(
        "order__merchant",
        "order__trader"
    ).prefetch_related(
        "order__merchant__telegram_groups",
        "order__trader__telegram_groups"
    ).get(id=appeal_id)

    merchant = appeal.order.merchant
    trader = appeal.order.trader

    merchant_groups = list(merchant.telegram_groups.all()) if merchant else []
    trader_groups = list(trader.telegram_groups.all()) if trader else []

    all_groups = list(set(merchant_groups) | set(trader_groups))

    return appeal, all_groups


async def _send_appeal_created_message(appeal_id):
    appeal, groups = await get_appeal_and_groups(appeal_id)
    message = (
        f"По ордеру {appeal.order.id} была создана апелляция на сумму {appeal.sum}\nid аппеляции - {appeal.id}, сейчас ее статус - {appeal.status}"
    )
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message)


async def _send_appeal_status_changed_message(appeal_id):
    appeal, groups = await get_appeal_and_groups(appeal_id)
    message = f"Апелляция {appeal.id} по ордеру {appeal.order.id} теперь {appeal.status}"
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message)
