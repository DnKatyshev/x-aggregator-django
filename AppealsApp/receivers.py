from django.db.models.signals import post_save
from django.dispatch import receiver
from AppealsApp.models import Appeal


@receiver(post_save, sender=Appeal)
def create_event_goal_created(created, instance, **kwargs):
    if created:
        instance.order.dispute()
    if instance.status == Appeal.Status.APPROVED:
        instance.order.completed()
    elif instance.status == Appeal.Status.CANCELLED:
        instance.order.canceled()
