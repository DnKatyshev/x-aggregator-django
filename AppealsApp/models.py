import mimetypes
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from FinanceApp.models import Orders

import logging
from UsersApp.models import UserAccounts
from MerchantApp.models import MerchantContracts
from TraderApp.models import TraderContractRange
from utils.calculate import CalcCourse

logger = logging.getLogger(__name__)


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

    class Reason(models.TextChoices):
        SAME_AMOUNT = "same_amount", "Same amount"
        CHANGED_AMOUNT = "changed_amount", "Changed amount"
        REPEAT_PAYMENT = "repeat_payment", "Repeat payment"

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
        max_length=255,
        null=True,
        blank=True,
        verbose_name="айди апелляции на интегрированном сервисе",
        help_text="айди апелляции на интегрированном сервисе",
    )
    reason = models.CharField(
        max_length=40,
        choices=Reason.choices,
        default=Reason.SAME_AMOUNT,
        verbose_name="причина",
    )

    class Meta:
        verbose_name = "Апелляции"
        verbose_name_plural = "Апелляции"

    def __str__(self):
        return f"Апелляция #{self.id} - Заявка {self.order.id} ({self.status})"

    def handle_status_change(self, is_new, old_status=None):
        if self.order.status != Orders.Status.DISPUTE:
            self.order.dispute()

        if self.order.status == APPEAL_TO_ORDER_STATUS_MAPPING[self.status]:
            logger.warning(f"{self.order.id} уже в нужном статусе, статус не изменен")
            return

        if self.order._validate_transition(APPEAL_TO_ORDER_STATUS_MAPPING[self.status]) == False:
            logger.warning(
                f"{self.order.id} переход из {self.order.status} в {APPEAL_TO_ORDER_STATUS_MAPPING[self.status]} не разрешен, статус не изменен"
            )
            return

        try:
            if self.status == Appeal.Status.APPROVED:
                if self.order.status != Orders.Status.COMPLETED:
                    self.order.recount_amounts(self.sum)
                    self.order.completed()
            elif self.status == Appeal.Status.CANCELLED:
                if self.order.status != Orders.Status.CANCELED:
                    self.order.canceled()
            logger.info("Calling send_appeal_status_changed_message for appeal %s", self.id)
        except Exception as e:
            logger.info(f"произошла ошибка во время обновления статуса ордера по апелляции {str(e)}")
            if not is_new:
                Appeal.objects.filter(id=self.id).update(status=old_status)

    def handle_is_repeat_payment(self):
        appeal = self
        incoming_amount = appeal.sum
        if appeal.is_repeat_payment:
            og_order = appeal.order
            merchant_contract = MerchantContracts.objects.filter(merchant=og_order.merchant, direction=og_order.direction).first()
            selected_range = (
                TraderContractRange.objects.filter(
                    contract__trader=og_order.trader,
                    contract__direction=og_order.direction,
                    min_limit__lte=incoming_amount,
                    max_limit__gte=incoming_amount,
                )
                .order_by("fee")
                .first()
            )
            outgoing, abs_fee = CalcCourse._basic_calc(
                og_order.rate,
                incoming_amount,
                merchant_contract.fee,
                og_order.rate > 1,
            )
            calc_data = CalcCourse().get(merchant_contract, incoming_amount)
            order_data = {
                "direction": og_order.direction,
                "merchant": og_order.merchant,
                "trader": og_order.trader,
                "requisite": og_order.requisite,
                "incoming_amount": incoming_amount,
                "outgoing_amount": outgoing,
                "country": og_order.country,
                "rate": calc_data["sm_course"],
                "stock_market": merchant_contract.stock_market,
                "invid": uuid.uuid4(),
                "card": og_order.card,
                "commission": abs_fee,
                "commission_trader": abs_fee * selected_range.fee * 0.1,
                "commission_agent": og_order.commission_agent,
                "merchant_deadline": merchant_contract.sla,
                "trader_deadline": merchant_contract.lifetime_order,
            }
            new_order = Orders.objects.create(**order_data)
            new_order.completed()

    def save(self, *args, **kwargs):
        order = self.order
        if self.pk and Appeal.objects.filter(pk=self.pk).exists():
            old_status = Appeal.objects.get(pk=self.pk).status
            is_new = False
        else:
            old_status = None
            is_new = True

        if not self.pk:
            # if self.status == Appeal.Status.PENDING:
            if Appeal.objects.filter(order=order, status=Appeal.Status.PENDING).exists():
                raise ValidationError("There is already a pending appeal for this order.")

        if not self.expiration_datetime:
            expire_time = order.merchant.contracts.filter(direction=order.direction).first().lifetime_order
            self.expiration_datetime = timezone.now() + timedelta(minutes=expire_time)

        if order.incoming_amount != self.sum:
            self.reason = Appeal.Reason.CHANGED_AMOUNT
        elif self.is_repeat_payment:
            self.reason = Appeal.Reason.REPEAT_PAYMENT
            self.handle_is_repeat_payment()
        else:
            self.reason = Appeal.Reason.SAME_AMOUNT

        if order.appeals.filter(reason=self.reason).exclude(id=self.id).exists():
            raise ValidationError("There is already a appeal with such reason.")

        super().save(*args, **kwargs)
        self.handle_status_change(is_new, old_status)


APPEAL_TO_ORDER_STATUS_MAPPING = {
    Appeal.Status.PENDING: Orders.Status.DISPUTE,
    Appeal.Status.CANCELLED: Orders.Status.CANCELED,
    Appeal.Status.APPROVED: Orders.Status.COMPLETED,
}
