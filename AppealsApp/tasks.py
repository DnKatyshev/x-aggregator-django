from celery import shared_task
from django.utils import timezone


@shared_task(bind=True, name="AppealsApp.tasks.approve_expired_appeals")
def approve_expired_appeals(self):
    from .models import Appeal

    now = timezone.now()
    expired_appeals = Appeal.objects.filter(expiration_datetime__lte=now, status=Appeal.Status.PENDING)
    for appeal in expired_appeals:
        appeal.status = Appeal.Status.APPROVED
        appeal.save()
