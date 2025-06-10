def get_service_name(callback_url):
    if "x-payments" in callback_url:
        return "x-payments"
    if "cryptopoly" in callback_url:
        return "cryptopoly"
    if "sweetsfintech" in callback_url:
        return "sweetsfintech"
    return ""
