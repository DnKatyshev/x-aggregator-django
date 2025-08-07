import pytest
from UsersApp.models import UserAccounts
from MerchantApp.models import Merchant, MerchantContracts
from TraderApp.models import Trader, TraderContract, TraderContractRange
from MainApp.models import Assets, Symbols, StockMarkets, Way, Banks, Countries, Currencies, Directions
from FinanceApp.models import Orders
from utils.calculate import CalcCourse
from OwnerApp.models import Owner


# Merchant User
@pytest.fixture
def user(db):
    return UserAccounts.objects.create_user(username="testuser", password="pass")


# Trader User
@pytest.fixture
def second_user(db):
    return UserAccounts.objects.create_user(username="testuser2", password="pass2")


@pytest.fixture(autouse=True)
def owner(db):
    owner_user = UserAccounts.objects.create_user(username="owner", password="ownerpass")
    return Owner.objects.create(
        user_account=owner_user,
        title="Owner",
    )


@pytest.fixture
def assets(db):
    return [
        Assets.objects.create(name="Рубль", code="RUB", readable="₽", accuracy=2, group=Assets.Group.FIAT),
        Assets.objects.create(name="Tether USD", code="USDT", readable="", accuracy=2, group=Assets.Group.STABLE),
    ]


@pytest.fixture
def rub_asset(assets):
    return assets[0]


@pytest.fixture
def usdt_asset(assets):
    return assets[1]


# TODO: можно расширить
@pytest.fixture
def symbols(assets):
    return [
        Symbols.objects.create(code="USDTRUB", left=assets[1], right=assets[0]),
        Symbols.objects.create(code="RUBUSDT", left=assets[0], right=assets[1]),
    ]


# TODO: можно расширить
@pytest.fixture
def countries(assets):
    return [
        Countries.objects.create(name="Россия", code="RUS", tel_code="+7", default_asset=assets[0]),
    ]


@pytest.fixture
def russia(countries):
    return countries[0]


@pytest.fixture
def any_bank_bank(russia):
    return Banks.objects.create(
        name="Любой банк",
        code="any-bank",
        country=russia,
    )


@pytest.fixture
def currencies(any_bank_bank, rub_asset, usdt_asset):
    return [
        Currencies.objects.create(name="Любой банк_Рубль", code="any-bank_rub", asset=rub_asset, bank=any_bank_bank),
        Currencies.objects.create(
            name="Tether USD",
            code="usdt_trc20",
            asset=usdt_asset,
        ),
    ]


@pytest.fixture
def rub_currency(currencies):
    return currencies[0]


@pytest.fixture
def usdt_currency(currencies):
    return currencies[1]


@pytest.fixture
def stock_market(symbols):
    stock_market = StockMarkets.objects.create(
        name="Rapira",
    )
    stock_market.symbols.set(symbols)
    return stock_market


@pytest.fixture
def ways(db):
    return [
        Way.objects.create(name="c2c", code="card"),
        Way.objects.create(name="СБП", code="sbp"),
    ]


# TODO: можно расширить
@pytest.fixture
def directions(currencies, symbols):
    return [
        # USDTRUB
        Directions.objects.create(give_away=currencies[1], receive=currencies[0], symbol=symbols[0]),
        # RUBUSDT
        Directions.objects.create(give_away=currencies[0], receive=currencies[1], symbol=symbols[1]),
    ]


@pytest.fixture
def rub_usdt_direction(directions):
    return directions[1]


@pytest.fixture
def usdt_rub_direction(directions):
    return directions[0]


@pytest.fixture
def merchant_and_contract(user, stock_market, rub_asset, rub_usdt_direction, ways):
    merchant = Merchant.objects.create(user_account=user, title="GOATXtestMerch", return_url="http://127.0.0.1:8000/")
    contract = MerchantContracts.objects.create(
        merchant=merchant,
        stock_market=stock_market,
        asset=rub_asset,
        direction=rub_usdt_direction,
        fee=9.5,
        min_amount=0.00,
        max_amount=100000.00,
    )
    contract.ways.set(ways)
    return merchant, contract


@pytest.fixture
def trader_and_contract(second_user, stock_market, rub_asset, rub_usdt_direction, ways):
    trader = Trader.objects.create(user_account=second_user, title="GoatxTestTrader")
    contract = TraderContract.objects.create(
        trader=trader,
        asset=rub_asset,
        direction=rub_usdt_direction,
    )
    contract.ways.set(ways)
    TraderContractRange.objects.create(contract=contract, min_limit=0.00, max_limit=100000.00, fee=8.25)
    return trader, contract


@pytest.fixture
def order(merchant_and_contract, trader_and_contract, rub_usdt_direction, russia, ways, stock_market):
    merchant, merchant_contract = merchant_and_contract
    trader, trader_contract = trader_and_contract

    order = Orders.objects.create(
        direction=rub_usdt_direction,
        merchant=merchant,
        trader=trader,
        incoming_amount=1000.00,
        outgoing_amount=000.00,
        country=russia,
        invid="1111111",
        ps_id="2222222",
        way=ways[0],
        stock_market=stock_market,
    )
    old_course = {"course": 0.01246, "calculated": True}
    calc = CalcCourse().get_all_fee(
        order.direction,
        order.incoming_amount,
        merchant_contract.stock_market,
        merchant_contract.fee,
        trader_contract.ranges.last().fee,
        agent_merch_fee_percent=0,
        agent_trader_fee_percent=0,
        old_course=old_course,
    )
    order.rate = calc.get("sm_course")
    order.outgoing_amount = calc.get("outgoing")
    order.commission = calc.get("abs_fee")
    order.commission_trader = calc.get("trader_fee")
    order.commission_merchant_agent = calc.get("agent_merch_fee")
    order.commission_trader_agent = calc.get("agent_trader_fee")
    order.merchant_agent = getattr(merchant_contract.agent_contract, "agent", None)
    order.trader_agent = trader_contract.agent_contract.agent if trader_contract and trader_contract.agent_contract else None
    order.commission_owner = calc.get("owner_fee")
    order.save()
    return order
