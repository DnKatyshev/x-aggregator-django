def get_service_name(callback_url):
    if "x-payments" in callback_url:
        return "x-payments"
    if "cryptopoly" in callback_url:
        return "cryptopoly"
    if "sweetsfintech" in callback_url:
        return "sweetsfintech"
    if "way2pay" in callback_url:
        return "way2pay"
    if "pandapay24" in callback_url:
        return "pandapay"
    if "fireex" in callback_url:
        return "fireex"
    if "payup" in callback_url:
        return "payup"
    if "bnpay" in callback_url:
        return "bnpay"
    return ""
