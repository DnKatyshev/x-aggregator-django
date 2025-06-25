import redis
import json
from django.conf import settings
from AppealsApp.models import Appeal
import logging

logger = logging.getLogger(__name__)

r = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)
QUEUE_NAME = "telegram_notifications"


def queue_appeal_message(appeal_id):
    appeal = (
        Appeal.objects.select_related("order__merchant", "order__trader")
        .prefetch_related("order__merchant__telegram_groups", "order__trader__telegram_groups")
        .get(id=appeal_id)
    )
    merchant = appeal.order.merchant
    trader = appeal.order.trader

    merchant_groups = list(merchant.telegram_groups.all()) if merchant else []
    trader_groups = list(trader.telegram_groups.all()) if trader else []
    all_groups = list(set(merchant_groups) | set(trader_groups))

    if appeal.status == Appeal.Status.PENDING:
        text = (
            f"По ордеру {appeal.order.id} была создана апелляция на сумму {appeal.sum}\n"
            f"id аппеляции - {appeal.id}, сейчас ее статус - {appeal.status}"
        )
    else:
        text = f"Апелляция {appeal.id} по ордеру {appeal.order.id} теперь {appeal.status}"

    for group in all_groups:
        payload = {
            "chat_id": group.chat_id,
            "text": text,
        }
        r.rpush(QUEUE_NAME, json.dumps(payload))
