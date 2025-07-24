import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from MerchantApp.integrations.wellbit import WellbitDataMap, HeaderTokenAuthentication, Wellbit

from .models import Deposit, Orders
from .tasks import check_deposit_payment_for_deposit, send_order_task


logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


@receiver(post_save, sender=Orders)
def order_created_handler(sender, instance, created, **kwargs):
    txn_logger.info(f"Update order: {instance.id} - {instance.status}", extra={"merchant": instance.merchant.id})

    # Проверяем, что заявка новая, статус "pending", есть URL
    # if created and instance.status == Orders.Status.PENDING:
    #     trader = instance.trader
    #     if trader.title in [
    #         "XPayments",
    #     ]:
    #         return
    #     if trader.address_sent:
    #         data = {
    #             "id": str(instance.id),
    #             "status": instance.status,
    #             "currency": instance.direction.give_away.code,
    #             "sum": instance.incoming_amount,
    #             "created_at": instance.created_at.isoformat(),
    #         }
    #         send_order_task.delay(trader.address_sent, data)
    #     else:
    #         logger.warning(f"Не возможно отправить заявку трейдеру {trader.title}, нет URL")
    def gen_data(instance, merchant):
        if merchant.title == "Wellbit":
            clean_data = WellbitDataMap({})
            status_reverse = {v: k for k, v in clean_data.STATUS_MAPPING.items()}
            payload = {
                "callback": "payment",
                "payment_id": instance.invid,
                "payment_status": status_reverse.get(instance.status),
            }
            signature = HeaderTokenAuthentication()._generate_hmac_signature_with_sorting(Wellbit().secret_key, payload)
            header = {"x-api-key": Wellbit().api_key, "x-api-token": signature}
            return payload, header
        else:
            payload = {
                "id": str(instance.id),
                "status": instance.status,
                "currency": instance.direction.give_away.code,
                "sum": instance.incoming_amount,
                "created_at": instance.created_at.isoformat(),
            }
            header = None
            return payload, header

    if not created:
        merchant = instance.merchant
        if merchant.callback_order:
            data, headers = gen_data(instance, merchant)
            send_order_task.delay(merchant.callback_order, data, headers=headers)
            logger.info(f"Уведомление отправлено {merchant.title}, Order ID: {instance.id}")
        else:
            logger.warning(f"Не удалось отправить уведомление, у {merchant.title} нет URL, Order ID: {instance.id}")


@receiver(post_save, sender=Deposit)
def on_deposit_created(sender, instance, created, **kwargs):
    if created:
        """
        Сигнал: при создании нового депозита запускаем асинхронную проверку поступления средств.
        """
        check_deposit_payment_for_deposit.delay(instance.id)
