import logging

from MainApp.models import Banks
from TraderApp.integrations.cryptopoly import Cryptopoly
from TraderApp.integrations.payup import PayUp
from TraderApp.integrations.xpayments import XPayments
from TraderApp.models import TraderBanks, Trader
from django.db import transaction

logger = logging.getLogger(__name__)


def mapping_banks():
    trader_banks = TraderBanks.objects.filter(trader__title='PayUp')
    payup_banks = PayUp().get_banks()
    for payup_bank in payup_banks:
        bank = Banks.objects.filter(code=payup_bank['name'])
        if not bank:
            bank = None
        else:
            bank = bank.first()
        trader = Trader.objects.get(title='PayUp')
        trader_banks.get_or_create(trader=trader, code=payup_bank['name'], defaults={'name': payup_bank['name'], 'goatx_bank': bank})

class MappingBanks:
    def __init__(self):
        self.partner_data = {
            'payup': PayUp().get_banks(),
            'xpayments': XPayments().get_banks(),
            # 'cryptopoly': Cryptopoly().get_banks(),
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
                    tb, created = TraderBanks.objects.update_or_create(
                        trader=trader,
                        code=code,
                        defaults={
                            'name': name,
                            'code_nspk': nspk,
                            'bik': bik,
                            'goatx_bank': self._get_goatx_bank(code)
                        }
                    )
                    if created:
                        logger.info(f"Created bank {code} for trader {trader.title}")

    def _get_goatx_bank(self, code):
        return Banks.objects.filter(code=code).first()

    def _payup_mapping(self, data):
        return (
            data['name'],
            data['name'],
            data.get('nspk_code'),
            data.get('bik_code')
        )

    def _xpayments_mapping(self, data):
        return (
            data['code'],
            data['name'],
            data.get('nspk_code'),
            data.get('bik')
        )

    def _cryptopoly_mapping(self, data):
        identifiers = data.get('identifiers', {})
        return (
            data['id'],
            data['name'],
            identifiers.get('nspk'),
            identifiers.get('bik')
        )
