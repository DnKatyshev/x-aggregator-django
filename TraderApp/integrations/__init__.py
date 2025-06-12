from TraderApp.integrations.cryptopoly import CryptopolyDataMap
from TraderApp.integrations.payup import PayupDataMap
from TraderApp.integrations.sweets import SweetsDataMap
from TraderApp.integrations.xpayments import XPayments, XPaymentsDataMap

ORDER_DATA = {
    "XPayments": XPaymentsDataMap,
    "PayUp": PayupDataMap,
    "Cryptopoly": CryptopolyDataMap,
    "Sweets": SweetsDataMap,
}

REQUEST_DATA = {
    "XPayments": XPayments,
    # "PayUp": PayupDataMap,
    # "Cryptopoly": CryptopolyDataMap,
    # "Sweets": SweetsDataMap,
}
