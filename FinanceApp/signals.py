import json
import logging
from urllib.parse import urlparse

from django.db.models.signals import post_save
from django.dispatch import receiver

from MerchantApp.integrations.honeymoney import HoneyMoneyDataMap, HoneyMoney
from MerchantApp.integrations.honeymoney import HeaderTokenAuthentication as HTAHoneyMoney
from MerchantApp.integrations.wellbit import WellbitDataMap, Wellbit
from MerchantApp.integrations.wellbit import HeaderTokenAuthentication as HTAWellbit
from MerchantApp.models import Merchant

from .models import Deposit, Orders
from .tasks import check_deposit_payment_for_deposit, send_order_task


logger = logging.getLogger(__name__)
txn_logger = logging.getLogger("transactions")


def send_callback(order: Orders):
    def gen_data(order_: Orders, merchant: Merchant):
        if merchant.title == "Wellbit":
            clean_data = WellbitDataMap({})
            status_reverse = {v: k for k, v in clean_data.STATUS_MAPPING.items()}
            payload = {
                "callback": "payment",
                "payment_id": order_.invid,
                "payment_status": status_reverse.get(order_.status),
            }
            signature = HTAWellbit()._generate_hmac_signature_with_sorting(Wellbit().secret_key, payload)
            header = {"x-api-key": Wellbit().api_key, "x-api-token": signature}
            return payload, header
        elif merchant.title == "HoneyMoney":
            clean_data = HoneyMoneyDataMap({})
            status_reverse = {v: k for k, v in clean_data.STATUS_MAPPING.items()}
            print(status_reverse)
            payload = {
                "hmId": order_.invid,
                "amount": order_.incoming_amount,
                "status": status_reverse.get(order_.status),
            }
            signature = HTAHoneyMoney()._generate_hmac_signature(json.dumps(payload), HoneyMoney().secret_key, urlparse(merchant.callback_order).path)
            header = {"Authorization": f"Bearer {HoneyMoney().api_key}", "X-Signature": signature, "Content-Type": "application/json"}
            return payload, header
        else:
            payload = {
                "id": str(order_.id),
                "invid": str(order_.invid),
                "status": order_.status,
                "currency": order_.requisite.currency.code,
                "sum": order_.incoming_amount,
                "created_at": order_.created_at.isoformat(),
            }
            header = None
            return payload, header

    if order.merchant.callback_order:
        data, headers = gen_data(order, order.merchant)
        print(f"!!!!! {data} {headers}")
        send_order_task.delay(order.merchant.callback_order, data, headers=headers)
        logger.info(f"Уведомление отправлено {order.merchant.title}, Order ID: {order.id}")
    else:
        logger.warning(f"Не удалось отправить уведомление, у {order.merchant.title} нет URL, Order ID: {order.id}")
    return


@receiver(post_save, sender=Orders)
def order_created_handler(sender, instance, created, **kwargs):
    txn_logger.info(f"Update order: {instance.id} - {instance.status}", extra={"merchant": instance.merchant.id})
    send_callback(instance)


@receiver(post_save, sender=Deposit)
def on_deposit_created(sender, instance, created, **kwargs):
    if created:
        """
        Сигнал: при создании нового депозита запускаем асинхронную проверку поступления средств.
        """
        check_deposit_payment_for_deposit.delay(instance.id)
