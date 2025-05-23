import hashlib


def get_create_appeal_signature(api_key, order_id, sum):
    key = f"{api_key}:{order_id}:{sum}"
    return hashlib.sha256(key.encode()).hexdigest()


def get_check_status_signature(api_key, order_id, appeal_id):
    key = f"{api_key}:{order_id}:{appeal_id}"
    return hashlib.sha256(key.encode()).hexdigest()


def get_receive_status_signature(api_key, order_id, appeal_id):
    key = f"{api_key}:{order_id}:{appeal_id}"
    return hashlib.sha256(key.encode()).hexdigest()


def get_add_file_signature(api_key, order_id, merchant_id):
    key = f"{api_key}:{order_id}:{merchant_id}"
    return hashlib.sha256(key.encode()).hexdigest()
