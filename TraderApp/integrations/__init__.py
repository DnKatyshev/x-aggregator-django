from TraderApp.integrations.pandapay import PandaPay
from TraderApp.integrations.xpayments import XPayments

from TraderApp.integrations.registry import ORDER_DATA

REQUEST_DATA = {
    "XPayments": XPayments,
    "PandaPay": PandaPay,
    # "PayUp": PayupDataMap,
    # "Cryptopoly": CryptopolyDataMap,
    # "Sweets": SweetsDataMap,
}
