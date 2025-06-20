import asyncio

from django.conf import settings
from django.core.management.base import BaseCommand

from bot.bot_worker import bot_worker


class Command(BaseCommand):
    help = "Запуск Telegram-бота"

    def handle(self, *args, **kwargs):
        if settings.BOT_TOKEN:
            asyncio.run(bot_worker())
