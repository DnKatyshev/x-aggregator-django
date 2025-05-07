from django.core.management.base import BaseCommand
from bot.main import main
import asyncio


class Command(BaseCommand):
    help = "Запуск Telegram-бота"

    def handle(self, *args, **kwargs):
        asyncio.run(main())
