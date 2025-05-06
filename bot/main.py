import asyncio
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from django.conf import settings

from .handlers import router

bot = Bot(token=settings.BOT_TOKEN)
dp = Dispatcher()
dp.include_router(router)


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
