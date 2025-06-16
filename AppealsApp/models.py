import mimetypes
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from FinanceApp.models import Orders
from UsersApp.models import UserAccounts


class File(models.Model):
    class Type(models.TextChoices):
        IMAGE = "image", "Image"
        DOCUMENT = "document", "Document"
        VIDEO = "video", "Video"

    class Side(models.TextChoices):
        MERCHANT = "merchant", "Merchant"
        TRADER = "trader", "Trader"

    file = models.FileField(upload_to="appeal_files/", verbose_name="файл")
    type = models.CharField(max_length=10, choices=Type.choices, verbose_name="тип файла")
    side = models.CharField(max_length=10, choices=Side.choices, verbose_name="сторона")
    created_datetime = models.DateTimeField(auto_now_add=True, null=True, blank=True, verbose_name="время создания")
    user = models.ForeignKey(UserAccounts, on_delete=models.CASCADE, related_name="files", verbose_name="пользователь", null=True)
    upload_url = models.CharField(max_length=255, verbose_name="url файла на платежке", blank=True, null=True)
    order = models.ForeignKey(Orders, on_delete=models.CASCADE, related_name="files", null=True)
    code = models.UUIDField(default=uuid.uuid4, editable=False)

    def __str__(self):
        return f"{self.get_type_display()} - {self.order.id if self.order else ''}"

    @property
    def mimetype(self) -> str:
        """Dynamically detects the MIME type based on the file's extension."""
        if not self.file:
            return None
        mimetype, _ = mimetypes.guess_type(self.file.name)
        return mimetype or "application/octet-stream"


class Appeal(models.Model):
    class Status(models.TextChoices):
        CANCELLED = "cancelled", "Cancelled"
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"

    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    order = models.ForeignKey(Orders, on_delete=models.CASCADE, related_name="appeals", verbose_name="Заказ")
    sum = models.IntegerField(default=0, verbose_name="сумма")
    user = models.ForeignKey(
        UserAccounts,
        on_delete=models.CASCADE,
        related_name="appeals",
        verbose_name="пользователь",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="статус",
    )
    files = models.ManyToManyField("File", related_name="appeals", blank=True, verbose_name="файлы")
    created_datetime = models.DateTimeField(auto_now_add=True, null=True, verbose_name="время создания")
    modified_datetime = models.DateTimeField(auto_now=True, db_index=True, verbose_name="время обновления")
    expiration_datetime = models.DateTimeField(db_index=True, blank=True, null=True, verbose_name="время истечения заявки")
    is_repeat_payment = models.BooleanField(
        default=False, verbose_name="апелляцию на второй платеж по старым реквизитам", help_text="апелляцию на второй платеж по старым реквизитам."
    )
    service_id = models.CharField(
        max_length=255, null=True, verbose_name="айди апелляции на интегрированном сервисе", help_text="айди апелляции на интегрированном сервисе"
    )

    class Meta:
        verbose_name = "Апелляции"
        verbose_name_plural = "Апелляции"

    def __str__(self):
        return f"Апелляция #{self.id} - Заявка {self.order.id} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.pk:
            if self.status == Appeal.Status.PENDING:
                if Appeal.objects.filter(order=self.order, status=Appeal.Status.PENDING).exists():
                    raise ValidationError("There is already a pending appeal for this order.")
        if not self.expiration_datetime:
            order = self.order
            expire_time = order.merchant.contracts.filter(direction=order.direction).first().lifetime_order
            self.expiration_datetime = timezone.now() + timedelta(minutes=expire_time)
        super().save(*args, **kwargs)
