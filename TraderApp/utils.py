import logging

from django.db import transaction

from MainApp.models import Banks
from TraderApp.integrations.bnpay import BNPay
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.fireex import Fireex
from TraderApp.integrations.goldenpay import GoldenPay
from TraderApp.integrations.pandapay import PandaPay
from TraderApp.integrations.payup import PayUp
from TraderApp.integrations.sweets import Sweets
from TraderApp.integrations.xpayments import XPayments
from TraderApp.integrations.paymatrix import Paymatrix
from TraderApp.integrations.aispay import AisPay
from TraderApp.models import Trader, TraderBanks

logger = logging.getLogger(__name__)


class MappingBanks:
    def __init__(self):
        self.partner_data = {
            "PayUp": PayUp().get_banks(),
            "XPayments": XPayments().get_banks(),
            "Cryptopoly": Cryptopoly().get_banks(),
            "Sweets": Sweets().get_banks(),
            "GoldenPay": GoldenPay().get_banks(),
            "PandaPay": PandaPay().get_banks(),
            "Fireex": Fireex().get_banks(),
            "BNPay": BNPay().get_banks(),
            "Paymatrix": Paymatrix().get_banks(),
            "AisPay": AisPay().get_banks(),
        }

    def mapping(self):
        traders = Trader.objects.all()
        for trader in traders:
            banks = self.partner_data.get(trader.title)
            if not banks:
                logger.warning(f"Нет данных банков для партнёра {trader.title}")
                continue
            mapper = getattr(self, f"_{trader.title.lower()}_mapping", None)
            if not callable(mapper):
                logger.warning(f"Нет метода маппинга для партнёра {trader.title}")
                continue
            for bank_data in banks:
                try:
                    code, name, nspk, bik = mapper(bank_data)
                except KeyError as e:
                    logger.error(f"Missing field in {trader.title} data: {e}")
                    continue
                with transaction.atomic():
                    tb, created = TraderBanks.objects.get_or_create(
                        trader=trader,
                        code=code,
                        defaults={"name": name, "code_nspk": nspk, "bik": bik, "goatx_bank": self._get_goatx_bank(code, name)},
                    )
                    if created:
                        logger.info(f"Created bank {code} for trader {trader.title}")

    def _get_goatx_bank(self, code, name):
        bank = Banks.objects.filter(code=code).first()
        if not bank:
            bank = Banks.objects.filter(name=name).first()
        return bank

    def _payup_mapping(self, data):
        return (data["name"], data["name"], data.get("nspk_code"), data.get("bik"))

    def _xpayments_mapping(self, data):
        return (data["code"], data["name"], data.get("code_nspk"), data.get("bik"))

    def _cryptopoly_mapping(self, data):
        # data = data.get("identifiers", {})
        return (data["code"], data["name"], data.get("code_nspk"), data.get("bik"))

    def _goldenpay_mapping(self, data):
        return (data, data, None, None)

    def _sweets_mapping(self, data):
        return (data, data, None, None)

    def _pandapay_mapping(self, data):
        return (data["Bank Code"], data["Bank Name"], None, None)

    def _fireex_mapping(self, data):
        return (data["code"], data["name"], data.get("code_nspk"), data.get("bik"))

    def _bnpay_mapping(self, data):
        return (data[0], data[1], None, None)

    def _paymatrix_mapping(self, data):
        return (data[0], data[1], None, None)

    def _aispay_mapping(self, data):
        return (data[0], data[1], None, None)
