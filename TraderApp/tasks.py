import logging

from celery import shared_task
from django.utils import timezone

from MerchantApp.utils import MerchantMappingBanks
from TraderApp.utils import MappingBanks

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=3600)
def periodic_mapping_banks(self):
    try:
        now = timezone.localtime()
        MappingBanks().mapping()
        MerchantMappingBanks().mapping()
        logger.info(f"[periodic_mapping_banks] Задача сработала: {now}")
    except Exception as exc:
        logger.error(f"Ошибка в periodic_mapping_banks: {exc}, попыкаем снова через {self.default_retry_delay} секунд")
        raise self.retry(exc=exc)
