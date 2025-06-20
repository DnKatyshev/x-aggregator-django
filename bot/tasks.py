from celery import shared_task
from bot.bot_queuer import queue_appeal_message
import logging

logger = logging.getLogger(__name__)


@shared_task()
def send_appeal_status_changed_message(appeal_id):
    queue_appeal_message(appeal_id)
