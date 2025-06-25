import asyncio
import json
import logging
import redis.asyncio as redis
from bot.main import bot
from django.conf import settings


REDIS_URL = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}"
QUEUE_NAME = "telegram_notifications"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def handle_notification(data):
    try:
        chat_id = data["chat_id"]
        text = data["text"]
        await bot.send_message(chat_id=chat_id, text=text)
        logger.info(f"Sent message to {chat_id}")
    except Exception:
        logger.exception("Failed to send message")


async def bot_worker():
    redis_client = await redis.from_url(REDIS_URL)
    logger.info("Bot worker started and listening...")

    while True:
        _, raw_data = await redis_client.blpop(QUEUE_NAME)
        data = json.loads(raw_data)
        await handle_notification(data)
