import logging
import requests

from FinanceApp.models import Orders
from MainApp.models import Symbols, StockMarkets, Directions
from MerchantApp.models import MerchantContracts
from TraderApp.models import TraderContract
from config.settings import URL_SMI

logger = logging.getLogger(__name__)


class SMIService:
    url = URL_SMI

    def _connect(self, target, params=None, headers=None):
        try:
            with requests.Session() as session:
                response = session.get(self.url + target, params=params,
                                       headers=headers or {"User-Agent": "XA-parser/1.0"},)
                response.raise_for_status()
                return response.json()
        except requests.exceptions.RequestException as e:
            logger.warning(f"Request failed: {e}")
            return None

    def get_course(self, symbol: Symbols = None, stock_market: StockMarkets = None) -> list:
        params = {}
        if symbol:
            params['symbol'] = symbol.code
        if stock_market:
            params['stock_market'] = stock_market.name
        return self._connect(target='sm-rates', params=params)

    def get_info(self) -> list:
        return self._connect(target='sm-info')
# TODO Курсы как вариант можно сохранять в редис для более быстрого доступа к ним


def calc_course(direction: Directions, incoming=0, fee=.0):
    """
    Калькуляция курса по направлению обмена
    :param direction: Считаем по направлению обмена
    :param incoming: входящая сумма обмена
    :param fee: коммиссия в процентах
    :return:
    """
    symbol = Symbols.objects.get(left=direction.give_away.asset, right=direction.receive.asset)
    course_dict = SMIService().get_course(symbol)[0]
    if not course_dict:
        logger.warning(f'Не удалось получить курс для направления {direction}')
        return None
    course = course_dict.get('course')  # биржевой курс
    fee_course = course * (1 - fee / 100) if not course_dict.get('calculated') else (1 / course) / (1 - fee / 100)
    outgoing = incoming * fee_course if not course_dict.get('calculated') else incoming / fee_course
    print(course, fee_course)
    print(incoming, outgoing)
    return {'course': fee_course, 'sm_course': course, 'sm': course_dict.get('stock_market'), 'outgoing': outgoing}


def calc_course_for_order(incoming: float, contract_merchant: MerchantContracts):
    symbol = Symbols.objects.get(left=contract_merchant.direction.give_away.asset, right=contract_merchant.direction.receive.asset)
    course_dict = SMIService().get_course(symbol=symbol, stock_market=contract_merchant.stock_market)[0]
    if not course_dict:
        logger.warning(f'Не удалось получить курс для направления {contract_merchant.direction} в бирже {contract_merchant.stock_market}')
        return None
    course = course_dict.get('course')
    fee_course = course * (1 - contract_merchant.fee / 100) if not course_dict.get('calculated') else (1 / course) / (1 - contract_merchant.fee / 100)
    outgoing = incoming * fee_course if not course_dict.get('calculated') else incoming / fee_course
    out_without_fee = incoming * course if not course_dict.get('calculated') else incoming / (1 / course)
    abs_fee = out_without_fee - outgoing
    return {'outgoing': outgoing, 'abs_fee': abs_fee}


class CalcCourse:
    def __init__(self, course):
        self.course = course
