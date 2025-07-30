import logging

from django.db import transaction

from MainApp.models import Banks
from MerchantApp.integrations.honeymoney import HoneyMoney
from MerchantApp.integrations.wellbit import Wellbit
from MerchantApp.models import Merchant, MerchantBanks

logger = logging.getLogger(__name__)


class MerchantMappingBanks:
    def __init__(self):
        self.partner_data = {
            "Wellbit": Wellbit().get_banks(),
            "HoneyMoney": HoneyMoney().get_banks(),
        }

    def mapping(self):
        merchants = Merchant.objects.all()
        for merchant in merchants:
            banks = self.partner_data.get(merchant.title)
            if not banks:
                logger.warning(f"Нет данных банков для партнёра {merchant.title}")
                continue
            mapper = getattr(self, f"_{merchant.title.lower()}_mapping", None)
            if not callable(mapper):
                logger.warning(f"Нет метода маппинга для партнёра {merchant.title}")
                continue
            for bank_data in banks:
                try:
                    code, name, nspk, bik = mapper(bank_data)
                except KeyError as e:
                    logger.error(f"Missing field in {merchant.title} data: {e}")
                    continue
                with transaction.atomic():
                    tb, created = MerchantBanks.objects.get_or_create(
                        merchant=merchant,
                        code=code,
                        defaults={"name": name, "code_nspk": nspk, "bik": bik, "goatx_bank": self._get_goatx_bank(code, name)},
                    )
                    if created:
                        logger.info(f"Created bank {code} for trader {merchant.title}")

    def _get_goatx_bank(self, code, name):
        bank = Banks.objects.filter(code=code).first()
        if not bank:
            bank = Banks.objects.filter(name=name).first()
        return bank

    def _wellbit_mapping(self, data):
        return (data["bank_code"], data["bank_name"], None, None)

    def _honeymoney_mapping(self, data):
        return (data, data, None, None)
