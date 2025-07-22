class DataMap:
    STATUS_MAPPING = {}
    operation_type = {}
    PAYMENT_METHOD_MAPPING = {}

    def __init__(self, raw: dict, new=True):
        self.raw = raw or {}
        self.new = new

    def id(self) -> str:
        return ""

    def operation(self) -> str:
        return ""

    def payment_method(self) -> str:
        return ""

    def status(self) -> str:
        return ""

    def incoming_amount(self) -> float:
        return 0.0

    def outgoing_amount(self) -> float:
        return 0.0

    def rate(self) -> float:
        return 0.0

    def bank(self) -> str:
        return ""

    def requisite_card(self) -> str:
        return ""

    def requisite_phone(self) -> str:
        return ""

    def requisite_bank_account(self) -> str:
        return ""

    def requisite_fio(self) -> str:
        return ""

    def status_url(self) -> str:
        return ""

    def is_valid(self) -> bool:
        """
        Проверка, что поступили реквизиты
        """
        return self.requisite_fio() and (self.requisite_card() or self.requisite_bank_account() or self.requisite_phone())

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
