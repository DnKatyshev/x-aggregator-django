import asyncio
import json
import logging
import redis.asyncio as redis
from bot.main import bot
from django.conf import settings
from redis.exceptions import ResponseError, ConnectionError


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
    redis_client = redis.from_url(REDIS_URL, decode_responses=True, retry_on_timeout=True)
    logger.info("Bot worker started and listening...")

    while True:
        try:
            result = await redis_client.blpop(QUEUE_NAME)
            if result is None:
                continue
            _, raw_data = result
            data = json.loads(raw_data)
            await handle_notification(data)

        except ResponseError as e:
            logger.warning(f"⚠️ Redis BLPOP interrupted: {e}. Retrying in 2s.")
            await asyncio.sleep(2)

        except ConnectionError as e:
            logger.warning(f"🔌 Redis connection error: {e}. Retrying in 5s.")
            await asyncio.sleep(5)
        except Exception as e:
            logger.exception(f"💥 Unexpected error in bot_worker - {e}")
            await asyncio.sleep(1)
