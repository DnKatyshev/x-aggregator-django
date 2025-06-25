import hashlib
import hmac
import json
import logging
import uuid

import httpx
from django.utils import timezone

from FinanceApp.models import Orders
from TraderApp.models import TraderBanks
from config.settings import PANDAPAY_API_KEY, PANDAPAY_SECRET


logger = logging.getLogger(__name__)

class PandaPay:
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "sbp": "SBP",
        # "worldwide": "",
    }

    def __init__(self, api_key: str = PANDAPAY_API_KEY, secret: str = PANDAPAY_SECRET):
        self.base_endpoint = "https://api.pandapay24.com"
        self.api_key = api_key
        self.secret = secret

    def _request(self, full_uri: str, payload=None, http_method: str = "POST", body_schema: str = "application/json"):
        headers, content = self._gen_header_and_payload(payload, body_schema)
        print(headers, content)
        response = httpx.request(http_method, self.base_endpoint + full_uri, headers=headers,
                                 content=json.dumps(content).encode("utf-8"))
        print(response.status_code)
        print(response.text)
        print(response.headers)
        return response.json()

    def _gen_header_and_payload(self, payload=None, body_schema: str = "application/json"):
        if payload is None:
            payload = {}
        signature, timestamp = self._sign(payload)
        headers = {
            "X-API-Key": f"{self.api_key}",
            "X-Signature": signature,
            "X-Timestamp": timestamp,
            "Content-Type": body_schema,
        }
        return headers, payload

    def _sign(self, payload: dict) -> tuple[str, str]:
        timestamp = str(int(timezone.now().timestamp()))
        message = timestamp + json.dumps(payload) if payload else timestamp
        logger.info(message)
        signature = hmac.new(key=self.secret.encode("utf-8"), msg=message.encode("utf-8"),
                             digestmod=hashlib.sha256).hexdigest()
        return signature, timestamp

    def create(self):
        uri = "/orders"
        payload = {
            "amount_rub": 1000,
            "countries": [
                "RUS"
            ],
            "currency": "RUB",
            # "customer_name": "John Doe",
            # "customer_requisite": "40817810155191164626",
            "idempotency_key": "00fea454-5826-42c3-840e-0a1dfbf33c98",
            "merchant_order_id": "12345",
            "requisite_type": "crossBorderTransfer"
        }
        return self._request(full_uri=uri, payload=payload)

    def create_order(self, order: Orders, way: str):
        payload = {
            "merchant_order_id": str(order.id),
            "countries": [order.country.code, ],
            "currency": order.direction.give_away.asset.code,
            "amount_rub": order.incoming_amount,
            "requisite_type": self.PAYMENT_METHOD_MAPPING.get(way),
            "idempotency_key": str(uuid.uuid4()),
        }
        return self._gen_header_and_payload(payload=payload)

    def check_order(self, order: Orders):
        url = order.check_status_url
        headers, _ = self._gen_header_and_payload()
        print(headers)
        logger.info(f"Checking: {headers}")
        response = httpx.get(url, headers=headers)
        logger.warning(response.text)
        return response

    def get_banks(self):
        return [
            {
                "Bank Code": "Activbank",
                "Bank Name": "Activbank",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "CapitalBank",
                "Bank Name": "Capital Bank",
                "Country": "Россия"
            },
            {
                "Bank Code": "M10",
                "Bank Name": "E-wallet (M10)",
                "Country": "Азербайджан"
            },
            {
                "Bank Code": "FincaBank",
                "Bank Name": "FINCA Банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "HamkorBank",
                "Bank Name": "Hamkor Bank",
                "Country": "Узбекистан"
            },
            {
                "Bank Code": "IpotekaBank",
                "Bank Name": "Ipoteka Bank",
                "Country": "Узбекистан"
            },
            {
                "Bank Code": "Matin",
                "Bank Name": "Matin",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "MBank",
                "Bank Name": "MBANK",
                "Country": "Кыргызстан"
            },
            {
                "Bank Code": "MilliyBank",
                "Bank Name": "Milliy (NBU) Bank",
                "Country": "Узбекистан"
            },
            {
                "Bank Code": "PayvandBank",
                "Bank Name": "Payvand Банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Spitamen",
                "Bank Name": "Spitamen Bank",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "TuronBank",
                "Bank Name": "Turon Bank",
                "Country": "Узбекистан"
            },
            {
                "Bank Code": "UniversalBank",
                "Bank Name": "Universal Bank",
                "Country": "Узбекистан"
            },
            {
                "Bank Code": "VKPay",
                "Bank Name": "VK Pay",
                "Country": "Россия"
            },
            {
                "Bank Code": "WalletOne",
                "Bank Name": "Wallet One",
                "Country": "Россия"
            },
            {
                "Bank Code": "ABRossia",
                "Bank Name": "АБ Россия",
                "Country": "Россия"
            },
            {
                "Bank Code": "AbsolutBank",
                "Bank Name": "Абсолют Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Avangard",
                "Bank Name": "Авангард",
                "Country": "Россия"
            },
            {
                "Bank Code": "AvitoWallet",
                "Bank Name": "Авитокошелек",
                "Country": "Россия"
            },
            {
                "Bank Code": "AsianPacificBank",
                "Bank Name": "Азиатско-Тихоокеанский Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "AziziMolia",
                "Bank Name": "Азизи Молия",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "AkbarsBank",
                "Bank Name": "Акбарс Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Alif",
                "Bank Name": "Алиф Банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Alfa",
                "Bank Name": "Альфа",
                "Country": "Россия"
            },
            {
                "Bank Code": "AMobile",
                "Bank Name": "А-мобайл Банк",
                "Country": "Абхазия"
            },
            {
                "Bank Code": "Amonat",
                "Bank Name": "Амонат",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Arvand",
                "Bank Name": "Арванд Банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "BakaiBank",
                "Bank Name": "Бакай Банк",
                "Country": "Кыргызстан"
            },
            {
                "Bank Code": "BankAvers",
                "Bank Name": "Банк Аверс",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankAccept",
                "Bank Name": "Банк Акцепт",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankVologzhanin",
                "Bank Name": "Банк Вологжанин",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankEkaterinburg",
                "Bank Name": "Банк Екатеринбург",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankZhivago",
                "Bank Name": "Банк Живаго",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankZarechye",
                "Bank Name": "Банк Заречье",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankZenit",
                "Bank Name": "Банк Зенит",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankIturup",
                "Bank Name": "Банк Итуруп",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankKremlevskiy",
                "Bank Name": "Банк Кремлевский",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankLevoberezhniy",
                "Bank Name": "Банк Левобережный",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankMoscowCity",
                "Bank Name": "Банк Москва Сити",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankObedinennyCapital",
                "Bank Name": "Банк Объединенный Капитал",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankOtkritie",
                "Bank Name": "Банк Открытие",
                "Country": "Россия"
            },
            {
                "Bank Code": "BankPSKB",
                "Bank Name": "Банк ПСКБ",
                "Country": "Россия"
            },
            {
                "Bank Code": "BBRBank",
                "Bank Name": "ББР Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "BjfBank",
                "Bank Name": "БЖФ Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "BCSBank",
                "Bank Name": "БКС Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "BSPB",
                "Bank Name": "БСПб",
                "Country": "Россия"
            },
            {
                "Bank Code": "Bystrobank",
                "Bank Name": "Быстробанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "WildberriesBank",
                "Bank Name": "Вайлдберриз Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "VenezBank",
                "Bank Name": "Венец Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "VTB",
                "Bank Name": "ВТБ",
                "Country": "Россия"
            },
            {
                "Bank Code": "Gazprombank",
                "Bank Name": "Газпромбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Gaztransbank",
                "Bank Name": "Газтрансбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Gazenergobank",
                "Bank Name": "Газэнергобанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Genbank",
                "Bank Name": "Генбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "DalnevostochniyBank",
                "Bank Name": "Дальневосточный Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Databank",
                "Bank Name": "Датабанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "DomRF",
                "Bank Name": "Дом.РФ",
                "Country": "Россия"
            },
            {
                "Bank Code": "DushanbeCity",
                "Bank Name": "Душанбе-Сити",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "EniseiskiyUnitedBank",
                "Bank Name": "Енисейский Объединенный Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ZemskyBank",
                "Bank Name": "Земский Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ImonInternational",
                "Bank Name": "Имон интернешнл",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Inbank",
                "Bank Name": "Инбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ICB",
                "Bank Name": "Инвестиционный кредитный банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "IngostrakhBank",
                "Bank Name": "Ингосстрах Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "IpakBank",
                "Bank Name": "Ипак Банк",
                "Country": "Азербайджан"
            },
            {
                "Bank Code": "Kamkombank",
                "Bank Name": "Камкомбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "KapitalBank",
                "Bank Name": "Капитал Банк",
                "Country": "Азербайджан"
            },
            {
                "Bank Code": "KBAgropromcredit",
                "Bank Name": "КБ Агропромкредит",
                "Country": "Россия"
            },
            {
                "Bank Code": "KBZHRBankKazani",
                "Bank Name": "КБЖР Банк Казани",
                "Country": "Россия"
            },
            {
                "Bank Code": "KBPoidem",
                "Bank Name": "КБ Пойдем",
                "Country": "Россия"
            },
            {
                "Bank Code": "KlyukvaBank",
                "Bank Name": "Клюква Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "CommercialBankTajikistan",
                "Bank Name": "Коммерцбанк Таджикистана",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "CompanionBank",
                "Bank Name": "Компаньон Банк",
                "Country": "Кыргызстан"
            },
            {
                "Bank Code": "KoshelevBank",
                "Bank Name": "Кошелев Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "CreditEuropeBank",
                "Bank Name": "Кредит Европа Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "KubanCredit",
                "Bank Name": "Кубань Кредит",
                "Country": "Россия"
            },
            {
                "Bank Code": "Kubantorgbank",
                "Bank Name": "Кубаньторгбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Kuznetskbusinessbank",
                "Bank Name": "Кузнецкбизнесбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "IbtBank",
                "Bank Name": "Международный Банк Таджикистана",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Metallinvestbank",
                "Bank Name": "Металлинвестбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Moneta",
                "Bank Name": "Монета",
                "Country": "Россия"
            },
            {
                "Bank Code": "MorskoyBank",
                "Bank Name": "Морской Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "MoscowCreditBank",
                "Bank Name": "Московский Кредитный Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Moskombank",
                "Bank Name": "Москомбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "MTBank",
                "Bank Name": "МТБанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "MTSBank",
                "Bank Name": "МТС Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "MTSMoney",
                "Bank Name": "МТС Деньги",
                "Country": "Россия"
            },
            {
                "Bank Code": "NationalBankOfUzbekistan",
                "Bank Name": "Национальный Банк Узбекистана",
                "Country": "Азербайджан"
            },
            {
                "Bank Code": "Vasl",
                "Bank Name": "НБКО Васл",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "NikoBank",
                "Bank Name": "Нико Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Novikombank",
                "Bank Name": "Новикомбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "NoviyVek",
                "Bank Name": "Новый Век",
                "Country": "Россия"
            },
            {
                "Bank Code": "NorvikBank",
                "Bank Name": "Норвик Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "OzonBank",
                "Bank Name": "Озон Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "OMoneyBank",
                "Bank Name": "О-Мани",
                "Country": "Кыргызстан"
            },
            {
                "Bank Code": "Oriyobank",
                "Bank Name": "Ориёнбонк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "OTPBank",
                "Bank Name": "ОТП Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "FirstInvestmentBank",
                "Bank Name": "Первый Инвестиционный Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "PochtaBank",
                "Bank Name": "Почта Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Promsvyazbank",
                "Bank Name": "Промсвязьбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "PUBankRossii",
                "Bank Name": "ПУ Банка России",
                "Country": "Россия"
            },
            {
                "Bank Code": "RuBank",
                "Bank Name": "Рy Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Raiffeisenbank",
                "Bank Name": "Райффайзенбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "RenaissanceBank",
                "Bank Name": "Ренессанс Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ResoCredit",
                "Bank Name": "Ресо Кредит Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "RNKB",
                "Bank Name": "РНКБ",
                "Country": "Россия"
            },
            {
                "Bank Code": "Rosbank",
                "Bank Name": "Росбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Rosselkhozbank",
                "Bank Name": "Россельхозбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "RussiaBank",
                "Bank Name": "Россия",
                "Country": "Россия"
            },
            {
                "Bank Code": "RostfinanceBank",
                "Bank Name": "Ростфинанс Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "RusskiyStandart",
                "Bank Name": "Русский Стандарт",
                "Country": "Россия"
            },
            {
                "Bank Code": "Sanoatsodirotbank",
                "Bank Name": "Саноатсодиротбонк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Sber",
                "Bank Name": "Сбер",
                "Country": "Россия"
            },
            {
                "Bank Code": "SvoyBank",
                "Bank Name": "Свой Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "SDMBank",
                "Bank Name": "СДМ Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Sinara",
                "Bank Name": "Синара",
                "Country": "Россия"
            },
            {
                "Bank Code": "Citibank",
                "Bank Name": "Ситибанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Sovcombank",
                "Bank Name": "Совкомбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Solidarnost",
                "Bank Name": "Солидарность",
                "Country": "Россия"
            },
            {
                "Bank Code": "SolidBank",
                "Bank Name": "Солид Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "SociumBank",
                "Bank Name": "Социум Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Surgutneftegaz",
                "Bank Name": "Сургутнефтегаз",
                "Country": "Россия"
            },
            {
                "Bank Code": "Tavhidbank",
                "Bank Name": "Тавхидбонк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Tatsotsbank",
                "Bank Name": "Татсоцбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Tinkoff",
                "Bank Name": "Тинькофф",
                "Country": "Россия"
            },
            {
                "Bank Code": "ToyotaBank",
                "Bank Name": "Тойота Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "TochkaBank",
                "Bank Name": "Точка Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "TransCapitalBank",
                "Bank Name": "ТрансКапиталБанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "UBRiR",
                "Bank Name": "УБРиР",
                "Country": "Россия"
            },
            {
                "Bank Code": "Uralsib",
                "Bank Name": "Уралсиб",
                "Country": "Россия"
            },
            {
                "Bank Code": "Forabank",
                "Bank Name": "Форабанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Forshtadt",
                "Bank Name": "Форштадт",
                "Country": "Россия"
            },
            {
                "Bank Code": "KhakasskiyMunicipalBank",
                "Bank Name": "Хакасский Муниципальный Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "HankorBank",
                "Bank Name": "Ханкор Банк",
                "Country": "Азербайджан"
            },
            {
                "Bank Code": "HomeBank",
                "Bank Name": "Хоум Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "TsifraBank",
                "Bank Name": "Цифра Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ChelindBank",
                "Bank Name": "Челиндбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ChelyabinvestBank",
                "Bank Name": "Челябинвест Банк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ChernomorskiyBank",
                "Bank Name": "Черноморский Банк Развития",
                "Country": "Россия"
            },
            {
                "Bank Code": "Expobank",
                "Bank Name": "Экспобанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "ElPlat",
                "Bank Name": "ЭлПлат",
                "Country": "Россия"
            },
            {
                "Bank Code": "Energobank",
                "Bank Name": "Энергобанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Energotransbank",
                "Bank Name": "Энерготрансбанк",
                "Country": "Россия"
            },
            {
                "Bank Code": "Eskhata",
                "Bank Name": "Эсхата Банк",
                "Country": "Таджикистан"
            },
            {
                "Bank Code": "Yoomoney",
                "Bank Name": "Юмани",
                "Country": "Россия"
            },
            {
                "Bank Code": "UniCredit",
                "Bank Name": "ЮниКредит",
                "Country": "Россия"
            },
            {
                "Bank Code": "Unistream",
                "Bank Name": "Юнистрим",
                "Country": "Россия"
            },
            {
                "Bank Code": "YandexBank",
                "Bank Name": "Яндекс Банк",
                "Country": "Россия"
            },
        ]


class PandaPayDataMap:
    STATUS_MAPPING = {
        "completed": Orders.Status.COMPLETED,
        "canceled": Orders.Status.CANCELED,
        "pending": Orders.Status.PENDING,
        "timeout": "",
        "traderNotFound": "",
    }
    OPERATION_TYPE = {
        "payin": "in",
        "payout": "out",
    }
    PAYMENT_METHOD_MAPPING = {
        "card": "card",
        "SBP": "sbp",
        "accountNumber": "",
        "crossBorderTransfer": "",
        "crossBorderCard": "",
        "internalTransfer": "",
        "NSPK": "",
        "phoneTopUp": "",
    }

    def __init__(self, raw: dict, new=True):
        """
        Тригер new для отличия обработки данных на создание заявки,
        либо обработки данных по колбеку при получении статуска как вариант
        """
        self.raw = raw or {}
        self.new = new

    def id(self) -> str:
        return self.raw.get("merchant_order_id", "").strip()

    def operation(self) -> str:
        return self.OPERATION_TYPE.get(self.raw.get("type", "payin"), "")

    def payment_method(self) -> str:
        requisite_data = self.raw.get("requisite_data", {})
        return self.PAYMENT_METHOD_MAPPING.get(requisite_data.get("type", ""), "")

    def status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get('status'), "")

    def incoming_amount(self) -> float:
        return self.raw.get("amount", 0.0)

    def outgoing_amount(self) -> float:
        return self.raw.get("amount_usdt", 0.0)

    def rate(self) -> float:
        return self.raw.get("exchange_rate", 0.0)

    def bank(self) -> str:
        requisite_data = self.raw.get("requisite_data", {})
        trader_bank = TraderBanks.objects.filter(trader__title="PandaPay",
                                                 code=requisite_data.get("bank_code")).first() if requisite_data.get("bank_code") else []
        goatx_bank = trader_bank.goatx_bank if trader_bank else ""
        return goatx_bank.code if goatx_bank else ""

    def requisite_card(self) -> str:
        requisite_data = self.raw.get("requisite_data", {})
        return requisite_data.get("requisites", "").strip() if self.payment_method() == "card" else ""

    def requisite_phone(self) -> str:
        requisite_data = self.raw.get("requisite_data", {})
        return requisite_data.get("requisites", "").strip() if self.payment_method() == "sbp" else ""

    def requisite_bank_account(self) -> str:
        return ""

    def requisite_fio(self) -> str:
        requisite_data = self.raw.get("requisite_data", {})
        return requisite_data.get("owner_full_name", "").strip()

    def status_url(self) -> str:
        return f"https://api.pandapay24.com/orders/{self.raw.get("uuid", "")}"

    def clean(self) -> dict:
        return {
            "id": self.id(),
            "operation": self.operation(),
            "payment_method": self.payment_method(),
            "status": self.status(),
            "incoming_amount": self.incoming_amount(),
            "outgoing_amount": self.outgoing_amount(),
            "rate": self.rate(),
            "bank": self.bank(),
            "requisite_card": self.requisite_card(),
            "requisite_phone": self.requisite_phone(),
            "requisite_bank_account": self.requisite_bank_account(),
            "requisite_fio": self.requisite_fio(),
            "status_url": self.status_url(),
        }

    def __str__(self) -> str:
        return str(self.clean())
