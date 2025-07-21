import json
import base64
from MerchantApp.models import Merchant, MerchantContracts
from TraderApp.models import Trader, TraderContract, TraderContractRange
from MainApp.models import Assets, Directions, StockMarkets, Way


REQUIRED_MERCHANT_CONTRACT_FIELDS = ["stock_market", "asset", "direction"]
REQUIRED_TRADER_CONTRACT_FIELDS = ["asset", "direction"]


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


def get_deserialized_required_agent_data(agent_data):
    return {
        "asset": Assets.objects.filter(id=agent_data["asset"]).first(),
        "direction": Directions.objects.filter(id=agent_data["direction"]).first(),
    }


def get_deserialized_merchant_agent_data(agent_data):
    return {
        **get_deserialized_required_agent_data(agent_data),
        "stock_market": StockMarkets.objects.filter(id=agent_data["stock_market"]).first(),
        "min_amount": agent_data.get("min_amount") if agent_data.get("min_amount") else 0.00,
        "max_amount": agent_data.get("max_amount") if agent_data.get("max_amount") else 0.00,
        "fee": agent_data.get("fee") if agent_data.get("fee") else 0.00,
    }


# Merchant creation
def create_merchant_with_agent_data(user_account, agent_data, agent):
    merchant = Merchant.objects.create(user_account=user_account, title=agent_data.get("title"), agent=agent)
    if not all(key in agent_data and agent_data[key] for key in REQUIRED_MERCHANT_CONTRACT_FIELDS):
        return merchant, None

    print(get_deserialized_merchant_agent_data(agent_data))
    merchant_contract = MerchantContracts.objects.create(
        merchant=merchant, agent_contract=agent.get_default_contract, **get_deserialized_merchant_agent_data(agent_data)
    )
    if "ways" in agent_data:
        merchant_contract.ways.set(Way.objects.filter(id__in=agent_data["ways"]))

    return merchant, merchant_contract


# Trader creation
def create_trader_contract_range_with_agent_data(trader_contract, agent_data):
    return TraderContractRange.objects.create(
        contract=trader_contract,
        min_limit=agent_data.get("min_amount", 0),
        max_limit=agent_data.get("max_amount", 0),
        fee=agent_data.get("fee", 0.00),
    )


def create_trader_with_agent_data(user_account, agent_data, agent):
    trader = Trader.objects.create(user_account=user_account, title=agent_data.get("title"), agent=agent)
    if not all(key in agent_data and agent_data[key] for key in REQUIRED_TRADER_CONTRACT_FIELDS):
        return trader, None

    trader_contract = TraderContract.objects.create(
        trader=trader,
        agent_contract=agent.get_default_contract,
        **get_deserialized_required_agent_data(agent_data),
    )
    if "ways" in agent_data:
        trader_contract.ways.set(Way.objects.filter(id__in=agent_data["ways"]))
    create_trader_contract_range_with_agent_data(trader_contract, agent_data)
    return trader, trader_contract
