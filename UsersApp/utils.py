import json
import base64
from MerchantApp.models import Merchant


def clean_and_decode_agent_code(agent_code: str) -> dict:
    """
    Очищает base64-подпись, декодирует и возвращает словарь.
    """
    if not agent_code:
        return {}
    agent_code = agent_code[7:-7]
    try:
        decoded_bytes = base64.urlsafe_b64decode(agent_code)
        decoded_str = decoded_bytes.decode("utf-8")
        return json.loads(decoded_str)
    except Exception as e:
        print("Decoding error:", e)
        return {}


REQUIRED_MERCHANT_KEYS = {
    "stock_market",
    "asset",
    "ways",
    "direction",
}


def create_merchant_with_agent_data(agent_data, agent):
    merchant = Merchant.objects.create(title=agent_data.get("title"), agent=agent)
