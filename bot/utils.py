import mimetypes
import os

from asgiref.sync import sync_to_async

from AppealsApp.models import File

from .models import TelegramGroup, TelegramUser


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


def detect_file_type(file_path):
    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        file_ext = os.path.splitext(file_path)[1].lower()
        file_type = None
        if file_ext in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
            file_type = File.Type.IMAGE
        elif file_ext in (".mp4", ".mov", ".avi", ".mkv"):
            file_type = File.Type.VIDEO
        elif file_ext in (".pdf", ".doc", ".docx", ".txt"):
            file_type = File.Type.DOCUMENT
        else:
            file_type = File.Type.DOCUMENT

        return file_type

    if mime_type.startswith("image/"):
        return File.Type.IMAGE
    elif mime_type.startswith("video/"):
        return File.Type.VIDEO
    else:
        return File.Type.DOCUMENT
