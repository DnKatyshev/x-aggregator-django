import hashlib
import hmac
import json
import logging
import uuid

import httpx
from django.utils import timezone

from FinanceApp.models import Orders
from TraderApp.integrations.basic import DataMap
from TraderApp.models import TraderBanks
from config.settings import AISPAY_API_KEY, AISPAY_SECRET
import hmac

logger = logging.getLogger(__name__)


class AisPay:
    PAYMENT_METHOD_MAPPING = {
        "card": 2,
        "sbp": 1,
        # "bank_account": 3
        # "worldwide": "",
    }

    def __init__(self, api_key: str = AISPAY_API_KEY):
        self.base_endpoint = "https://aispay.pro"
        self.api_key = api_key
        self.webhook_url = "https://goatx.me/api/order/webhook/AisPay/"

    def _gen_header_and_payload(self, payload=None, body_schema: str = "application/json"):
        if payload is None:
            payload = {}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": body_schema,
        }
        return headers, payload

    def create_order(self, order: Orders, way: str) -> dict:
        data = {
            "client": str(order.merchant.id),
            "merchant_request_id": str(order.id),
            "initial_amount": float(order.incoming_amount),
            "webhook_url": self.webhook_url,
            "payment_method": self.PAYMENT_METHOD_MAPPING.get(way),
        }
        headers, payload = self._gen_header_and_payload(data)
        return headers, payload

    def get_banks(self) -> dict:
        return [
            ("5b8100bf-e723-4d12-a49b-58651ea3ce18", "Сбербанк"),
            ("a0204840-f544-4ffc-a0d0-272315d3e33b", "T-Банк"),
            ("54feff35-02e7-47e2-8274-bb9d3b05f4d1", "Банк ВТБ"),
            ("dde8bfab-b0c1-4f64-81b7-c5534d6d7496", "АЛЬФА-БАНК"),
            ("13a96a64-e47f-48db-8fa4-4b298db1ec2b", "Райффайзенбанк"),
            ("38268adc-c2b1-40be-8049-e7539745deaf", "Банк ОТКРЫТИЕ"),
            ("28916d07-d518-44fe-b38b-225f40ad1223", "Газпромбанк"),
            ("390a740b-5023-4711-a69b-5a811cd1b623", "Промсвязьбанк"),
            ("8f09e1f6-7334-4b5d-a27a-2e4dcf730516", "Совкомбанк"),
            ("131a403a-1266-4163-a2fb-da74c0520d8f", "РОСБАНК"),
            ("0253ff3b-35fd-4a92-9f58-77c7687cf2ef", "Россельхозбанк"),
            ("e800aa31-dfa1-4cb5-aa68-ca74fe065b2e", "МОСКОВСКИЙ КРЕДИТНЫЙ БАНК"),
            ("6defc796-5e10-4f70-af86-d74a0e105a53", "ЮниКредит Банк"),
            ("0a34cbea-f223-4482-9737-eec292d72b6d", "Банк Синара"),
            ("483e9f17-b74e-42e4-b4df-1eba46a3779d", "Газэнергобанк"),
            ("b3e45cdc-15cc-4d88-b3f9-c2f6795741ab", "АКБ АВАНГАРД"),
            ("505afecc-4456-4214-8bee-fcddca04a2fd", "ПНКО ЭЛПЛАТ"),
            ("6af51a03-56c0-4d5c-a605-f25aa325aaf9", "РНКБ Банк"),
            ("0ed23256-3c5a-4466-989e-035d9e436658", "Экспобанк"),
            ("9104eb23-d6b8-45eb-b307-b2147c524c19", "Банк ВБРР"),
            ("0bc994bd-5ffb-420b-922d-9854e7c00864", "АБ РОССИЯ"),
            ("882a2b59-2a13-4d2c-b0f6-5d3a7a319329", "КБ Хлынов"),
            ("e1005d65-aee3-4205-81c0-64447117ac0f", "Бланк банк"),
            ("6b978a5c-16cf-4b01-91bf-d740d8e650b3", "КБ Солидарность"),
            ("7c077be2-f6e1-4a18-955f-4a4b208ff355", "Банк ДОМ.РФ"),
            ("ab4f730e-fc35-40ff-9df0-76fbae50c281", "Хакасский муниципальный банк"),
            ("5f50182f-0b9c-4526-bb15-7fe4c23ff779", "МТС-Банк"),
            ("a759eb84-8d23-4d31-a852-2e6bd2eefe44", "Банк ПСКБ"),
            ("ac26a97c-fce0-42f3-90f7-bd164c70000c", "Банк Левобережный"),
            ("e6a3a76c-9bf0-4932-842d-45f02fe2e9d1", "АК БАРС БАНК"),
            ("efc24d74-5116-457a-9693-6a5fa68cd547", "КБ РостФинанс"),
            ("d592336c-1882-4e55-91aa-c2f5c3cb7610", "БыстроБанк"),
            ("06d8d7b8-f59e-43b5-a956-b8434771ffef", "МС Банк Рус"),
            ("17e9d1f0-2cbc-406e-80c6-8b5bf7c27b07", "Кредит Европа Банк (Россия)"),
            ("7c0c25fc-2a57-4416-bb08-4ed49e70c2b9", "АКБ Алмазэргиэнбанк"),
            ("11af54a8-fbcb-40dc-a22b-45ea53928b02", "ИК Банк"),
            ("9c1a3e87-d9a8-4b0a-87b7-0e59c027a648", "БАНК ОРЕНБУРГ"),
            ("6954eb74-ff6c-4313-af6f-31dc6e68f1ba", "КБ АГРОПРОМКРЕДИТ"),
            ("4b248972-f911-43a1-931f-73bd39281d4c", "АКБ Энергобанк"),
            ("e4347d58-7a4b-4d09-83fd-b519814f3efc", "КОШЕЛЕВ-БАНК"),
            ("73816fca-0e87-467b-8f16-81b949414c9b", "СДМ-Банк"),
            ("921598b5-85d0-4b74-8a99-ef9e99ae9866", "МБ Банк"),
            ("19bea083-eed8-4600-8424-284fe00b0ee1", "АКБ Абсолют Банк"),
            ("9efc242f-81ef-4a7d-99de-be6187ec045a", "КБ Модульбанк"),
            ("0438dc5c-30a2-467f-a9cc-286754a93e7b", "Банк Акцепт"),
            ("23b1b6ad-1b61-46f1-9f55-3560d2d3a4d1", "КБ ЭНЕРГОТРАНСБАНК"),
            ("992d477a-6980-4ac7-b435-4b88ba424d6a", "СИБСОЦБАНК"),
            ("05f1ad4f-e267-4a99-99d9-4e8a4db1b31a", "Банк Развитие-Столица"),
            ("0d7e84c9-cc3a-44da-8b34-b134fbc89b32", "Банк РЕСО Кредит"),
            ("f8454497-e0a6-4285-909a-cb315bcb161e", "Банк Санкт-Петербург"),
            ("abcbc9e1-ad08-404d-94bd-d796c2fd3749", "КБ Кубань Кредит"),
            ("df037db7-79bc-48ad-9037-a6b45b544ae4", "Банк НОВИКОМ (НОВИКОМБАНК)"),
            ("9667b1b9-9492-48a2-b183-02d41e9314d7", "РосДорБанк"),
            ("77140969-72b4-49e8-be31-c5823c37b06b", "СКБ Приморья Примсоцбанк"),
            ("96a670dc-37b0-4bf9-a77a-462cce7cf4db", "Банк Саратов"),
            ("6e326304-c7b7-47ee-b3f9-3a63d0b1d732", "Таврический Банк"),
            ("29bfae41-dad1-418a-8e6c-b43001b4850b", "Тольяттихимбанк"),
            ("588ad0c1-3c3c-4301-91a0-1c68df1478db", "Банк Кремлевский"),
            ("057dd816-8651-406b-bb3a-990889103ac4", "ТКБ БАНК"),
            ("2dc3e7ab-d505-4913-aa31-9526de47cc65", "ЧЕЛЯБИНВЕСТБАНК"),
            ("9de9f43f-045e-4c8f-9ad4-8a6ff3e5a1f6", "АКБ Держава"),
            ("2d415cbe-2ace-4a0d-9620-bd425fc5cfb9", "НБД-Банк"),
            ("72554bd8-f244-4e48-830f-120813764046", "БАНК СНГБ"),
            ("32b8df7d-d7d7-4c35-b797-0c2a8fbb2d2d", "АИКБ Енисейский объединенный банк"),
            ("7624da23-ce06-4f66-8947-5aa2f3ca8783", "Банк Венец"),
            ("fdf201ba-0376-4e23-bebf-ade8a64e99a0", "Почта Банк"),
            ("163efdc2-bea2-476d-adde-6c140c9ddf95", "Банк Русский Стандарт"),
            ("a41b9715-79ad-4e68-accb-4697a0d3cc23", "Дальневосточный банк"),
            ("36828828-25d9-4e04-b81d-473096877d10", "Банк Интеза"),
            ("7d5da6b2-7a84-4593-9e1b-90ef2a7aea29", "ГЕНБАНК"),
            ("c63a5927-27e9-43a1-9299-2449ae9f85f8", "ВУЗ-банк"),
            ("cfeb0c1d-5672-4516-900e-bdb202ce2046", "УРАЛПРОМБАНК"),
            ("5f6a08ec-3f3f-4f3b-964c-7ffd0f717aa0", "Банк Национальный стандарт"),
            ("248f78c7-cbe4-4d72-ad41-a49fdf50ee12", "Банк Екатеринбург"),
            ("dde4e550-e522-4945-8800-40dd919824e0", "МОРСКОЙ БАНК"),
            ("ff4ba8d0-5435-4c3f-926e-c3ea5df85984", "Кредит Урал Банк"),
            ("1a366e89-c073-43c1-ba9b-b93b726918fe", "Углеметбанк"),
            ("32193d9f-8f3e-4fe6-82a4-80c8ea230a5c", "Авто Финанс Банк"),
            ("b92a9311-f2ed-4f28-8588-660213deb6e8", "КБ СТРОЙЛЕСБАНК"),
            ("9b8a33b2-ede6-4b97-b272-d62fa0639202", "Банк ИТУРУП"),
            ("a240e02b-df7f-4298-a43b-1818f7756dda", "Первый Инвестиционный Банк"),
            ("2b22800d-7457-41b0-993e-89773f9c14b0", "Газтрансбанк"),
            ("3e2c52f7-2aec-4a1e-8137-b8a9e3d3c3be", "ЧЕЛИНДБАНК"),
            ("2a3f37da-f1c1-47be-9c19-834294f3b9d9", "НИКО-БАНК"),
            ("045aca2b-8350-43f4-a2f3-32de99c6bb24", "НОКССБАНК"),
            ("ec2b3cfc-7298-4650-a71e-aa49d2fa26d9", "ВЛАДБИЗНЕСБАНК"),
            ("6d8faf62-4c91-422e-8eee-a51e60194074", "Кузнецкбизнесбанк"),
            ("fcd5944a-626a-4c41-8e9a-e562ea590770", "Томскпромстройбанк"),
            ("e6b7a484-e7c9-451e-b0ba-a19351716030", "АКБ МЕЖДУНАРОДНЫЙ ФИНАНСОВЫЙ КЛУБ"),
            ("e0d6a92e-8ec9-4ac6-a79d-9d809e148ffa", "АКБ Форштадт"),
            ("a6ecdbc6-2d77-43ce-9a04-9af4a04500da", "АКБ Солид"),
            ("bf03da0e-8255-4655-8712-c5afab4a356a", "Банк АЛЕКСАНДРОВСКИЙ"),
            ("43bc1741-deca-46c8-8548-5a93b3c2ae09", "АКИБАНК"),
            ("7321eec3-fe1d-456f-b29f-e49b5841217a", "Нацинвестпромбанк"),
            ("9c51f4d4-eb3f-41b3-8415-4ae9819dcd7b", "АКБ Алеф-Банк"),
            ("0832bd0d-e709-4441-bbab-22a42d1c4d8f", "КБ ВНЕШФИНБАНК"),
            ("63e895c8-8cc0-4ec9-9d7c-d41f1170631b", "КБ Урал ФД"),
            ("1456a224-0dee-4e3d-9cc8-296c2e216dd4", "КБ АРЕСБАНК"),
            ("1c9d0119-745f-4886-b4a7-5998cc133918", "Северный Народный Банк"),
            ("bc18160e-f773-4257-802e-076c109ee385", "Банк Объединенный капитал"),
            ("e4edb1b3-1410-422b-952d-3d415d2e0bb4", "ТАТСОЦБАНК"),
            ("ea5d923d-3c85-4ee5-bf3d-0cefaf4f9d02", "Норвик Банк"),
            ("9c691ab2-53bd-4a71-8166-e93650a1efda", "НС Банк"),
            ("5f619219-9081-4014-bd74-07c38e814390", "Земский банк"),
            ("fec0044b-b056-494d-8957-55f29f0fe44e", "Банк Аверс"),
            ("9c260d54-a7dc-4113-a96f-0e22ebe9f1da", "КБ РУСНАРБАНК"),
            ("ac4d6dd8-566d-47a4-9d35-edb939cd33ec", "РЕАЛИСТ БАНК"),
            ("f66f830f-1d9e-4f72-a747-7a2982531a58", "Эс-Би-Ай Банк"),
            ("41412092-0f66-4c06-9592-0a7247cf5728", "МЕТКОМБАНК"),
            ("1d775d59-c177-4bbf-9c8e-e5a57d775b53", "КБЭР Банк Казани"),
            ("ee53c64f-7b61-4b81-a59d-62c875917f11", "АКБ Трансстройбанк"),
            ("8119b088-0aea-4d49-ba3c-4b10942e8b61", "Банк Заречье"),
            ("a410c8f6-d453-482d-9af3-f791161552e6", "КБ Центр-инвест"),
            ("6645685e-57e3-4aeb-b336-f92bb32177a2", "Датабанк"),
            ("99cdfbb2-3a1e-46ca-984f-ce18f0734293", "КБ Гарант-Инвест"),
            ("40679019-39e3-4254-b7f8-9bbaf281c3db", "СОЦИУМ-БАНК"),
            ("e712a380-c22d-4589-a10a-3cfbfc972115", "КБ СИНКО-БАНК"),
            ("51faaa00-6a0f-4a50-b1c9-4cd71eb53f81", "ИШБАНК"),
            ("a2128b69-e1ab-435b-94e7-d2044316e9fc", "Банк ЗЕНИТ"),
            ("9d3fa729-6019-4baa-8e11-338d23e47eb6", "АКБ ФОРА-БАНК"),
            ("d349a2ff-ff99-4739-85d6-fd4aa00f0624", "МП Банк"),
            ("392edb1a-a128-4b51-b69e-a2ea01bd58ce", "Банк БКФ"),
            ("e9e2aeb7-be69-4ced-851d-577a3af264a3", "ГОРБАНК"),
            ("f33ded4e-9a2a-4d3a-bfad-7b3af6a63e6d", "МОСКОМБАНК"),
            ("2909032a-9838-4bbc-b1a6-37b7f1876bf8", "Тимер Банк"),
            ("f948328b-429a-444d-879a-ba2c7904c8b9", "КБ Ситибанк"),
            ("ca2cd70d-985a-438e-b805-fc440140a35a", "Автоторгбанк"),
            ("ec2b1f62-1a3f-453b-93f4-5a0cb286082a", "БАНК УРАЛСИБ"),
            ("b0914d27-59ef-4036-b258-0b88ad37c7df", "Ингосстрах Банк"),
            ("23d22c31-2af4-4d6d-92fd-86cdd949b384", "Русьуниверсалбанк"),
            ("628a7856-1d8c-425f-b985-eefee6fc404c", "КБ УБРиР"),
            ("ba7ac387-d2e7-4fb2-9273-8c29b1032ddd", "АКБ Приморье"),
            ("3f432651-d713-4631-9edc-e09ceb580589", "Банк ИПБ"),
            ("24b0d4e7-5e85-46a6-8eab-50a56d89b5c4", "КБ Пойдём!"),
            ("97fc54eb-d1c2-44a2-a350-2ad7961422e6", "АКБ ТЕНДЕР-БАНК"),
            ("2189bc6d-0138-4e00-bcc1-9f496428d61b", "ОТП Банк"),
            ("098c3bf8-6ea5-4062-b1ef-e61211da4ccd", "КБ Крокус-Банк"),
            ("658e7868-3bcd-4b53-9ad0-c503f529fd36", "Хоум кредит"),
            ("35a4df56-63a7-418c-84b1-bc885f221457", "КБ Ренессанс Кредит"),
            ("508c9a09-cd21-457d-9533-524636428601", "УКБ Белгородсоцбанк"),
            ("c2d8df41-3232-47cb-b854-e642055e5e0c", "Хайс Банк"),
            ("71b012d3-c9e7-4233-ba1c-f99f7d888a19", "Севергазбанк"),
            ("c3983308-e54d-4946-ad23-7e11886eeeb5", "АКБ НРБанк"),
            ("f70eed70-562f-4cb6-865f-d4dac549e219", "КБ Москоммерцбанк"),
            ("5e2d71b2-a61b-415f-b7a3-24edadbecb7c", "Кубаньторгбанк"),
            ("d5a6882f-7831-4c33-9fab-220220d7676a", "УКБ Новобанк"),
            ("effd8fc7-5a98-4821-822a-35bc221b47d0", "НК Банк"),
            ("ada0b4c8-f454-4fce-939f-825f9710af58", "Тойота Банк"),
            ("38877004-e965-4c9f-b9e5-1f42d1045539", "ББР Банк"),
            ("014d0deb-0022-4135-b346-ad381dd45479", "АКБ Ланта-Банк"),
            ("639000ee-5486-4750-93cd-efc026866bbd", "КБ Долинск"),
            ("c633f270-eb30-4a15-8b9b-b2beb4079106", "Банк Финсервис"),
            ("f4cad0da-fed9-479c-8349-73c2426e8e43", "КБ ЮНИСТРИМ"),
            ("7ed8ad23-e519-471d-92e1-156ff8d4afa3", "КБ Новый век"),
            ("cd642586-f405-4d45-9d2a-b4f92c543459", "Банк МБА-МОСКВА"),
            ("75a9444a-1c39-49c5-9754-47aea8f56e24", "БКС Банк"),
            ("adba664e-2d09-44b1-984b-d20281cfc273", "АКБ СЛАВИЯ"),
            ("14d39fd1-cf25-4828-b54a-7bca05fd5aba", "АКБ ЕВРОФИНАНС МОСНАРБАНК"),
            ("603669b7-e0d4-48fa-93b0-6bc70ac48a1f", "Яндекс Банк"),
            ("a6cb0291-d499-4b50-ad1a-cbebf5388afa", "Банк БЖФ"),
            ("552d5c1c-05dc-4245-af51-20723ec0ecb4", "КБ ЛОКО-Банк"),
            ("93b6e277-abce-4149-895f-9f9a2fdfb0fc", "БАНК МОСКВА-СИТИ"),
            ("8bb91232-92ea-4663-a8af-a96f21742049", "Драйв Клик Банк"),
            ("b720a7ae-bead-4418-b968-1a37574cac65", "ГУТА-БАНК"),
            ("07da8c29-9d1e-4d1b-91a9-aaac2d1b928a", "ФИНСТАР БАНК"),
            ("b2b5581d-2afc-4f04-86a0-2e86a5ada070", "банк Раунд"),
            ("96a17d20-0238-433d-9c30-d1244b174187", "Прио-Внешторгбанк"),
            ("3594ff8b-93c7-41f1-bf42-bd714f80bc60", "Инбанк"),
            ("ca0ec416-ec1d-4958-bade-c993696d8cb1", "Уралфинанс"),
            ("67c55775-6911-4a6c-a462-836651340a30", "Банк Агророс"),
            ("9d784ef5-0830-4053-b9f6-f36802e06cb5", "ЮГ-Инвестбанк"),
            ("681a7335-b569-43b2-8a3c-39ab75dc5256", "ЦентроКредит"),
            ("e82b9d60-03bc-4e6f-a318-389d06b6b8ca", "Снежинский"),
            ("dcd5d87c-495f-45f0-a337-f05c8b5df9a3", "Банк ФИНАМ"),
            ("3eaa3f55-110c-4dfc-816a-aaa754dcbf9b", "Банк Точка"),
            ("9b035edf-6a8e-441b-8cc9-7b8a3c389665", "банк Элита"),
            ("e04a45db-ad87-4aeb-bf67-9adb706c07d0", "Металлинвестбанк"),
            ("c4f41a18-97c3-4931-bdf7-785c2c8b0b71", "ПроБанк"),
            ("2a554aea-9c49-4452-9200-db7649a1ae11", "Цифра банк"),
            ("462435c8-8cb5-4b00-a041-80dbfb5b072c", "Озон Банк (Ozon)"),
            ("75e096ff-f1a1-4f8d-b971-b6bc32eca4e1", "Первый Дортрансбанк"),
            ("183b54a5-d755-4f6f-8d3f-b8cddae023ce", "ЦМРБанк"),
            ("8b9a991f-a542-40ca-ab88-897256bea49d", "Банк Оранжевый"),
            ("37008cf6-57f8-451e-a82f-694ae70603fc", "ИКБР ЯРИНТЕРБАНК"),
            ("6a9341fe-ca18-4fb5-b4de-44495d5ef96f", "Азиатско-Тихоокеанский Банк"),
            ("0a335884-c061-4625-8f71-56a1ad2da549", "МТС Деньги"),
        ]


class AisPayDataMap(DataMap):
    STATUS_MAPPING = {"FAILED": Orders.Status.CANCELED, "PROCESSING": Orders.Status.PENDING, "SUCCESS": Orders.Status.COMPLETED}
    operation_type = {}
    PAYMENT_METHOD_MAPPING = {
        2: "card",
        1: "sbp",
    }

    def __init__(self, raw: dict, new=True):
        self.raw = raw or {}
        self.new = new

    def id(self) -> str:
        return self.raw.get("request_proprietary_id")

    def operation(self) -> str:
        return "in"

    def payment_method(self) -> str:
        return self.PAYMENT_METHOD_MAPPING.get(self.raw.get("payment_method"), "")

    def status(self) -> str:
        return self.STATUS_MAPPING.get(self.raw.get("status"), "")

    def incoming_amount(self) -> float:
        return self.raw.get("amount_to_pay", 0.0)

    def outgoing_amount(self) -> float:
        return self.raw.get("crypto_amount", 0.0)

    def rate(self) -> float:
        return self.raw.get("crypto_rate", 0.0)

    def bank(self) -> str:
        if (bank_id := self.raw.get("bank_id", None)) is None:
            return ""
        if (bank := TraderBanks.objects.filter(trader__title="AisPay", code=bank_id).first()) is None:
            return ""
        return bank.goatx_bank.code

    def requisite_card(self) -> str:
        return self.raw.get("card_number", "")

    def requisite_phone(self) -> str:
        return self.raw.get("phone_number", "")

    def requisite_bank_account(self) -> str:
        return self.raw.get("bank_account", None) or self.raw.get("bic_number", None) or ""

    def requisite_fio(self) -> str:
        return self.raw.get("name", "")

    def validate_signature(self):
        if not self.new:
            if "sign" not in self.raw:
                return False
            sign = self.raw.pop("sign")
            msg = json.dumps(self.raw, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            generated_signature = hmac.new(key=AISPAY_SECRET.encode("utf-8"), msg=msg, digestmod=hashlib.sha256).hexdigest()
            return generated_signature == sign
        return True

    def __str__(self) -> str:
        return str(self.clean())
