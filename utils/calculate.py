import logging

import httpx

from config.settings import URL_SMI
from MainApp.models import Directions, StockMarkets, Symbols
from MerchantApp.models import MerchantContracts

logger = logging.getLogger(__name__)


class SMIService:
    url = URL_SMI

    def _connect(self, target, params=None, headers=None):
        default_headers = headers if headers else {"User-Agent": "XA-parser/1.0"}
        try:
            with httpx.Client() as client:
                response = client.get(self.url + target, params=params, headers=default_headers)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            logger.warning(f"Request failed: {e} url {self.url + target}")
            return None

    def get_course(self, symbol: Symbols = None, stock_market: StockMarkets = None) -> list:
        params = {}
        if symbol:
            params["symbol"] = symbol.code
        if stock_market:
            params["stock_market"] = stock_market.name
        courses = self._connect(target="sm-rates", params=params)
        if not courses:
            logger.warning(f"Не удалось получить курс {symbol} в бирже {stock_market}")
            raise
        return courses

    def get_info(self) -> list:
        return self._connect(target="sm-info")


class CalcCourse:
    @staticmethod
    def _basic_calc(course, incoming: float = 0.0, fee: float = 0.0, trigger=False) -> tuple[float, float]:
        """
        Функция калькуляции возвращает результат отношение курса к текущей валюте, если требуется с вычетом комиссии
        :param course: Биржевой курс
        :param incoming: Входящая сумма
        :param fee: Применяемая комиссия
        :param trigger: Если курс 80 к 1 то True, если 1 к 80 то False
        :return: outgoing, abs_fee
        """
        fee_course = course * (1 - fee / 100) if not trigger else (1 / course) / (1 - fee / 100)
        outgoing = incoming * fee_course if not trigger else incoming / fee_course
        out_without_fee = incoming * course if not trigger else incoming / (1 / course)
        abs_fee = out_without_fee - outgoing
        return outgoing, abs_fee

    def get(self, contract_merchant: MerchantContracts, incoming: float) -> dict:
        """
        Метод рассчитывает исходя из условий контракта мерчанта.
        :param contract_merchant: Контракт по которому считаем
        :param incoming: Входящая сумма
        :return: outgoing, abs_fee, sm_course
        """
        symbol = contract_merchant.direction.symbol
        course_dict = SMIService().get_course(symbol=symbol, stock_market=contract_merchant.stock_market)[0]
        if not course_dict:
            logger.warning(f"Не удалось получить курс {contract_merchant.direction.symbol} в бирже {contract_merchant.stock_market}")
            raise
        outgoing, abs_fee = self._basic_calc(
            course_dict.get("course"),
            incoming,
            contract_merchant.fee,
            course_dict.get("calculated"),
        )
        return {
            "outgoing": outgoing,
            "abs_fee": abs_fee,
            "sm_course": course_dict.get("course"),
            "sm": course_dict.get("stock_market"),
        }

    def direction(self, direction: Directions, incoming=0.0, fee=0.0, stock_market=None) -> dict:
        """
        Калькуляция курса по направлению обмена.
        :param direction: Считаем по направлению обмена
        :param incoming: Входящая сумма обмена
        :param fee: Комиссия в процентах
        :param stock_market: Предпочитаемая биржа, в ином случае будет первая из списка биржа
        :return: sm_course, sm, outgoing, abs_fee
        """
        course_dict = SMIService().get_course(direction.symbol, stock_market)[0]
        if not course_dict:
            logger.warning(f"Не удалось получить курс для направления {direction}")
            raise
        course = course_dict.get("course")
        outgoing, abs_fee = self._basic_calc(course, incoming, fee, course_dict.get("calculated"))
        return {
            "sm_course": course,
            "sm": course_dict.get("stock_market"),
            "outgoing": outgoing,
            "abs_fee": abs_fee,
        }

    def get_all_fee(
        self,
        direction: Directions,
        incoming: float,
        stock_market,
        merchant_fee_percent=0.0,
        trader_fee_percent=0.0,
        agent_merch_fee_percent=0.0,
        agent_trader_fee_percent=0.0,
        old_course=None,
    ) -> dict:
        """
        Метод рассчитывает все комиссии
        :param direction:
        :param incoming:
        :param stock_market:
        :param merchant_fee_percent:
        :param trader_fee_percent:
        :param agent_merch_fee_percent:
        :param agent_trader_fee_percent:
        :return: outgoing, abs_fee, trader_fee, agent_merch_fee, agent_trader_fee, owner_fee, sm_course, sm
        """

        symbol = direction.symbol
        if old_course:
            course_dict = old_course
        else:
            course_dict = SMIService().get_course(symbol=symbol, stock_market=stock_market)[0]
            print(course_dict)
        if not course_dict:
            logger.warning(f"Не удалось получить курс {direction.symbol} в бирже {stock_market}")
            raise

        outgoing, abs_fee = self._basic_calc(course_dict.get("course"), incoming, merchant_fee_percent, course_dict.get("calculated"))
        _, trader_fee = self._basic_calc(course_dict.get("course"), incoming, trader_fee_percent, course_dict.get("calculated"))
        _, agent_merch_fee = self._basic_calc(course_dict.get("course"), incoming, agent_merch_fee_percent, course_dict.get("calculated"))
        _, agent_trader_fee = self._basic_calc(course_dict.get("course"), incoming, agent_trader_fee_percent, course_dict.get("calculated"))
        owner_fee = abs_fee - trader_fee - agent_merch_fee - agent_trader_fee
        return {
            "outgoing": outgoing,
            "abs_fee": abs_fee,
            "trader_fee": trader_fee,
            "agent_merch_fee": agent_merch_fee,
            "agent_trader_fee": agent_trader_fee,
            "owner_fee": owner_fee,
            "sm_course": course_dict.get("course"),
            "sm": course_dict.get("stock_market"),
        }
