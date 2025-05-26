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
def get_merchant_and_groups(appeal_id):
    appeal = Appeal.objects.select_related("order__merchant").prefetch_related("order__merchant__telegram_groups").get(id=appeal_id)
    merchant = appeal.order.merchant
    groups = list(merchant.telegram_groups.all())
    return appeal, merchant, groups


async def _send_appeal_created_message(appeal_id):
    appeal, merchant, groups = await get_merchant_and_groups(appeal_id)
    if not merchant:
        return
    message = (
        f"По ордеру {appeal.order.id} была создана аппеляция на сумму {appeal.sum}\nid аппеляции - {appeal.id}, сейчас ее статус - {appeal.status}"
    )
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message)


async def _send_appeal_status_changed_message(appeal_id):
    appeal, merchant, groups = await get_merchant_and_groups(appeal_id)
    if not merchant:
        return
    message = f"Аппеляция {appeal.id} по ордеру {appeal.order.id} теперь {appeal.status}"
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message)
