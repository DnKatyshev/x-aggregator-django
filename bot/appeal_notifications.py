from asgiref.sync import sync_to_async
from bot.main import bot


@sync_to_async
def get_merchant_and_groups(appeal):
    merchant = appeal.order.merchant
    groups = list(merchant.telegram_groups.all())
    return merchant, groups


async def appeal_created_message(appeal):
    merchant, groups = await get_merchant_and_groups(appeal)
    if merchant is None:
        return
    message_text = (
        f"По ордеру {appeal.order.id} была создана аппеляция на сумму {appeal.sum}\nid аппеляции - {appeal.id}, сейчас ее статус - {appeal.status}"
    )
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message_text)


async def appeal_status_changed_message(appeal):
    merchant, groups = await get_merchant_and_groups(appeal)
    if merchant is None:
        return
    message_text = f"Аппеляция {appeal.id} по ордеру {appeal.order.id} теперь {appeal.status}"
    for group in groups:
        await bot.send_message(chat_id=group.chat_id, text=message_text)
