# Celery-задача для удаления неактивных записей

from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from TraderApp.models import TraderDetails


@shared_task
def remove_old_inactive_trader_details():
    threshold_date = timezone.now() - timedelta(
        days=180
    )  # Удаляем записи, неактивные более 6 месяцев
    deleted_count, _ = TraderDetails.objects.filter(
        is_details_active=False, blocked_at__lte=threshold_date
    ).delete()
    return f"Deleted {deleted_count} old inactive trader details"
