from TraderApp.integrations.bnpay import BNPayDataMap
from TraderApp.integrations.cryptopoly import CryptopolyDataMap
from TraderApp.integrations.fireex import FireexDataMap
from TraderApp.integrations.goldenpay import GoldenPayDataMap
from TraderApp.integrations.pandapay import PandaPayDataMap, PandaPay
from TraderApp.integrations.payup import PayupDataMap
from TraderApp.integrations.sweets import SweetsDataMap
from TraderApp.integrations.xpayments import XPayments, XPaymentsDataMap
from TraderApp.integrations.paymatrix import PaymatrixDataMap


ORDER_DATA = {
    "XPayments": XPaymentsDataMap,
    "PayUp": PayupDataMap,
    "Cryptopoly": CryptopolyDataMap,
    "Sweets": SweetsDataMap,
    "GoldenPay": GoldenPayDataMap,
    "PandaPay": PandaPayDataMap,
    "Fireex": FireexDataMap,
    "BNPay": BNPayDataMap,
    "Paymatrix": PaymatrixDataMap,
}

REQUEST_DATA = {
    "XPayments": XPayments,
    "PandaPay": PandaPay,
    # "PayUp": PayupDataMap,
    # "Cryptopoly": CryptopolyDataMap,
    # "Sweets": SweetsDataMap,
}
