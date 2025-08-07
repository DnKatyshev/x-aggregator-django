class DataMap:
    STATUS_MAPPING = {}
    operation_type = {}
    PAYMENT_METHOD_MAPPING = {}

    def __init__(self, raw: dict, new=True):
        self.raw = raw or {}
        self.new = new

        self.id = self._id()
        self.operation = self._operation()
        self.payment_method = self._payment_method()
        self.status = self._status()
        self.incoming_amount = self._incoming_amount()
        self.outgoing_amount = self._outgoing_amount()
        self.rate = self._rate()
        self.bank = self._bank()
        self.requisite_card = self._requisite_card()
        self.requisite_phone = self._requisite_phone()
        self.requisite_bank_account = self._requisite_bank_account()
        self.requisite_fio = self._requisite_fio()
        self.status_url = self._status_url()
        self.signature = self._signature()

    def _id(self) -> str:
        return ""

    def _operation(self) -> str:
        return ""

    def _payment_method(self) -> str:
        return ""

    def _status(self) -> str:
        return ""

    def _incoming_amount(self) -> float:
        return 0.0

    def _outgoing_amount(self) -> float:
        return 0.0

    def _rate(self) -> float:
        return 0.0

    def _bank(self) -> str:
        return ""

    def _requisite_card(self) -> str:
        return ""

    def _requisite_phone(self) -> str:
        return ""

    def _requisite_bank_account(self) -> str:
        return ""

    def _requisite_fio(self) -> str:
        return ""

    def _status_url(self) -> str:
        return ""

    def _signature(self) -> str:
        return ""

    def is_valid(self) -> bool:
        """
        Проверка, что поступили реквизиты
        """
        return self.requisite_fio and (self.requisite_card or self.requisite_bank_account or self.requisite_phone)

    def clean(self) -> dict:
        return {
            "id": self.id,
            "operation": self.operation,
            "payment_method": self.payment_method,
            "status": self.status,
            "incoming_amount": self.incoming_amount,
            "outgoing_amount": self.outgoing_amount,
            "rate": self.rate,
            "bank": self.bank,
            "requisite_card": self.requisite_card,
            "requisite_phone": self.requisite_phone,
            "requisite_bank_account": self.requisite_bank_account,
            "requisite_fio": self.requisite_fio,
            "status_url": self.status_url,
        }

    def __str__(self) -> str:
        return str(self.clean())
