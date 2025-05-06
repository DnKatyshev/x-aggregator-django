from asgiref.sync import sync_to_async
from .models import TelegramUser, TelegramGroup


@sync_to_async
def get_or_create_telegram_user(user):
    return TelegramUser.objects.get_or_create(user_id=user.id, defaults={"username": user.username})


@sync_to_async
def get_or_create_telegram_group(chat):
    return TelegramGroup.objects.get_or_create(chat_id=chat.id, defaults={"title": chat.title or "Без названия"})


@sync_to_async
def add_user_to_group(tg_user, tg_group):
    tg_group.users.add(tg_user)


async def save_user_and_group(message):
    user = message.from_user
    chat = message.chat

    tg_user, _ = await get_or_create_telegram_user(user)

    tg_group, _ = await get_or_create_telegram_group(chat)

    await add_user_to_group(tg_user, tg_group)
