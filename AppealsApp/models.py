from django.db import models
from FinanceApp.models import Orders
from UsersApp.models import UserAccounts
import uuid
from datetime import timedelta
from django.utils import timezone


class File(models.Model):
    class Type(models.TextChoices):
        CHECK = "check", "Check"
        EXTRACT = "extract", "Extract"
        VIDEO = "video", "Video"

    class Category(models.TextChoices):
        PHOTO = "photo", "Photo"
        SCREENSHOT = "screenshot", "Screenshot"
        FILE = "file", "File"
        VIDEO = "video", "Video"

    class Side(models.TextChoices):
        MERCHANT = "merchant", "Merchant"
        TRADER = "trader", "Trader"

    file = models.FileField(upload_to="appeal_files/")
    type = models.CharField(max_length=10, choices=Type.choices)
    category = models.CharField(max_length=15, choices=Category.choices)
    side = models.CharField(max_length=10, choices=Side.choices)
    created_datetime = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self):
        return f"{self.get_type_display()} - {self.get_category_display()} ({self.get_side_display()})"


class Appeal(models.Model):
    class Status(models.TextChoices):
        CANCELLED = "cancelled", "Cancelled"
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"

    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    order = models.ForeignKey(Orders, on_delete=models.CASCADE, related_name="appeals")
    sum = models.IntegerField(default=0)
    user = models.ForeignKey(
        UserAccounts, on_delete=models.CASCADE, related_name="appeals"
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )
    files = models.ManyToManyField("File", related_name="appeals", blank=True)
    created_datetime = models.DateTimeField(auto_now_add=True, null=True)
    modified_datetime = models.DateTimeField(auto_now=True, db_index=True)
    expiration_datetime = models.DateTimeField(db_index=True, blank=True, null=True)

    class Meta:
        verbose_name = "Аппеляция"
        verbose_name_plural = "Аппеляции"

    def __str__(self):
        return f"Аппеляция #{self.id} - Заявка {self.order.id} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.expiration_datetime:
            base_time = self.created_datetime or timezone.now()
            self.expiration_datetime = base_time + timedelta(minutes=30)
        super().save(*args, **kwargs)
