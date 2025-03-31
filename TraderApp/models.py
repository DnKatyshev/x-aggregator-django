import uuid
from django.db import models
from decimal import Decimal

# Модель для Трейдера с дополнительными полями
class Trader(models.Model):
    id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )  # Идентификатор трейдера

    user_account = models.ForeignKey(
        "accounts.UserAccounts", 
        on_delete=models.CASCADE, 
        related_name="trader", 
        verbose_name="Пользователь",  # Пользователь, связанный с трейдером
        blank=False, 
        null=False
    )

    is_active = models.BooleanField(
        default=True, verbose_name='Разрешение на работу трейдера'
    )  # Разрешение на работу трейдера (активен ли трейдер)

    # ask about these 3 current_balance, frozen_balance, reward
    current_balance = models.DecimalField(
        max_digits=20, decimal_places=6, default=Decimal('0.000000'), verbose_name='Актуальный баланс трейдера'
    )  # Актуальный баланс трейдера

    frozen_balance = models.DecimalField(
        max_digits=20, decimal_places=6, default=Decimal('0.000000'), verbose_name='Замороженный баланс трейдера'
    )  # Замороженный баланс трейдера (например, для ставок или неполных операций)
    # ask about this why save reward in database
    reward = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name='Вознаграждение трейдера', blank=True, null=True
    )  # Вознаграждение трейдера за выполненную работу

    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата создания"
    )  # Дата и время создания записи трейдера

    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="Дата обновления"
    )  # Дата и время последнего обновления данных трейдера

    # Метод сохранения с округлением значений баланса и вознаграждения
    def save(self, *args, **kwargs):
        if self.current_balance is not None:
            self.current_balance = round(self.current_balance, 6)  # Округление баланса до 6 знаков после запятой
        if self.frozen_balance is not None:
            self.frozen_balance = round(self.frozen_balance, 6)  # Округление замороженного баланса
        if self.reward is not None:
            self.reward = round(self.reward, 2)  # Округление вознаграждения до 2 знаков после запятой
        super().save(*args, **kwargs)  # Сохранение объекта в базу данных

    class Meta:
        verbose_name = "Трейдер"
        verbose_name_plural = "Трейдеры"
    
    def __str__(self):
        return f"Trader {self.name} ({self.id})"


#TraderContract model must contain commission_percent, 

# здесь мы выставляем условия трейдеру(применимо для роли трейдер)
# Контракт несет в себе условия которые мы будем ему давать.Только мы создаем контракт с выбором мерча.
# id, trader, birja, napravlenie, time_completion, time_lifetime_order,  min_limit, max_limit, sla, commision
# 1 Направление- метод по которому будет он нам отдавать поток(прием или выплаты)
# 2 Fee-процент который нам дает процент 
# 3 Сurrency-валюта по который будет он нам отдавать поток
# 4 Bank-не всегда применимо, но это нам позволяет давать условия по конкретным банкам(по дефолту стоит любой)
# 5 Payment- Метод по которому будет настроен контракт(по дефолту стоит любой)
# 6 Минимальный лимит- чек по которому будет он направлять заявки(минимально если ставим 1000 рублей, то ниже 1000 система не примет заявку от мерча)
# 7 Максимальный лимит- по которому чек будет максимально заходить от клиента нам в систему, если стоит максимальный чек 100.000 то заявка выше этой суммы не зайдет к нам в систему.


# Модель для контракта с трейдером
class TraderContract(models.Model):
    # Уникальный идентификатор для контракта
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Трейдер, с которым заключен контракт (ссылка на модель трейдера)
    trader = models.ForeignKey('Trader', on_delete=models.CASCADE, verbose_name="Трейдер")

    # Биржа, на которой действует контракт (например, Binance, Kraken)
    exchange = models.CharField(max_length=255, verbose_name="Биржа")

    # Направление - метод, по которому трейдер будет передавать потоки (например, прием или выплаты)
    direction = models.CharField(max_length=255, verbose_name="Направление")

    # Время завершения контракта (например, дата окончания)
    time_completion = models.DateTimeField(verbose_name="Время завершения контракта")

    # Время жизни заявки (например, время жизни ордера в системе)
    lifetime_order = models.IntegerField(verbose_name="Время жизни ордера (в минутах)")

    # Минимальный лимит для заявки от трейдера (например, минимальная сумма, от которой будет приниматься заявка)
    min_limit = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Минимальный лимит")

    # Максимальный лимит для заявки от трейдера (например, максимальная сумма, которую трейдер может передать)
    max_limit = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Максимальный лимит")

    # SLA (Service Level Agreement) - соглашение о сроках выполнения заявки
    sla = models.CharField(max_length=255, verbose_name="SLA (соглашение о сроках)")

    # Комиссия трейдера по данному контракту
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"), verbose_name="Комиссия трейдера (%)")

    # Валюта, по которой трейдер будет передавать поток (например, рубли, доллары)
    currency = models.CharField(max_length=255, verbose_name="Валюта")

    # Банк, через который будут проходить операции (не всегда применимо)
    bank = models.CharField(max_length=255, blank=True, null=True, verbose_name="Банк")

    # Метод платежа, по которому будет настроен контракт (например, банковский перевод, криптовалюта)
    payment_method = models.CharField(max_length=255, blank=True, null=True, verbose_name="Метод платежа")

    # Дата создания контракта
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания контракта")

    # Дата последнего обновления контракта
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата последнего обновления контракта")

    class Meta:
        verbose_name = "Контракт трейдера"
        verbose_name_plural = "Контракты трейдеров"

    # Строковое представление контракта
    def __str__(self):
        return f"Контракт с трейдером {self.trader} на бирже {self.birja} - {self.currency} ({self.napravlenie})"

# Модель для настроек процента трейдера
class Settings(models.Model):
    # Уникальный идентификатор для каждой записи
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Роль, для которой предназначены настройки (поставщик, торговец, трейдер)
    class PercentSettingsRole(models.TextChoices):
        PROVIDER = 'PROVIDER'  # Поставщик
        MERCHANT = 'MERCHANT'  # Торговец
        TRAIDER = 'TRAIDER'    # Трейдер

    percent_settings_role = models.CharField(max_length=50, choices=PercentSettingsRole.choices, verbose_name="Для кого настройка?")
    country = models.CharField(max_length=255, verbose_name='Страна/Регион')
    currency = models.CharField(max_length=255, verbose_name='Валюта')
    
    # Метод, применяемый для настроек (например, банковский метод)
    method = models.CharField(max_length=255, verbose_name='Метод')
    rate = models.FloatField(default=.00, verbose_name='Курс')
    
    # Банк, если применимо (может быть пустым)
    bank = models.CharField(max_length=255, blank=True, null=True, verbose_name='Банк')
    
    deposit_percent = models.FloatField(default=.0, verbose_name='Процент с депозита')
    withdraw_percent = models.FloatField(default=.0, verbose_name='Процент с вывода')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Настройки валютных курсов и процентов"
        verbose_name_plural = "Настройки валютных курсов и процентов"

    def __str__(self):
        return f"{self.percent_settings_role} - {self.country} - {self.currency} - ({self.method})"

# Модель для пополнений (Депозиты)
class Deposit(models.Model):
    id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False
    )  # Идентификатор пополнения

    trader = models.ForeignKey(
        Trader, 
        on_delete=models.CASCADE, 
        related_name="deposits", 
        verbose_name="Трейдер"
    )  # Трейдер, который пополняет свой депозит

    amount = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Сумма пополнения"
    )  # Сумма пополнения в USDT

    deposit_type = models.CharField(
        max_length=50, choices=[("insurance", "Страховой"), ("working", "Рабочий")], 
        verbose_name="Тип депозита"
    )  # Тип депозита (страховой или рабочий)

    status = models.BooleanField(
        default=False, verbose_name="Статус пополнения"
    )  # Статус пополнения (закрыт или нет)

    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата пополнения"
    )  # Дата и время пополнения

    class Meta:
        verbose_name = "Пополнение трейдера"
        verbose_name_plural = "Пополнения трейдеров"

    def __str__(self):
        return f"Deposit {self.id} for Trader {self.trader.id}"


#Additional models
class CredsTrader(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user_id = models.ForeignKey(Trader, on_delete=models.CASCADE, verbose_name="Трейдер")
    phone_id = models.ForeignKey('TraderPhone', on_delete=models.CASCADE, verbose_name='Телефон трейдера')

    card_number = models.CharField(max_length=16, blank=True, null=True, verbose_name='Номер карты')
    method = models.CharField(max_length=255, verbose_name='Метод сделки')
    bank = models.CharField(max_length=255, blank=True, null=True, verbose_name='Банк карты')
    holder = models.CharField(max_length=255, blank=True, null=True, verbose_name='Инициалы держателя карты')
    status = models.BooleanField(default=False, verbose_name='Активно?')

    max_op = models.IntegerField(default=10, verbose_name='Максимальное кол-во сделок в один момент')

    country = models.CharField(max_length=50, verbose_name='Регион')
    currency = models.CharField(max_length=50, verbose_name='Валюта')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Сущность данных карт трейдера"
        verbose_name_plural = "Сущность данных карт трейдера"


#why we need this model, if we can add in model Trader any field to filer them
class Group(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    title = models.CharField(max_length=100, blank=True, null=True, verbose_name="Название")
    status = models.BooleanField(default=False, verbose_name='Активно?')

    total_raward = models.FloatField(default=.00, verbose_name='Общее кол-во вознаграждений в группе')

    include_self = models.BooleanField(default=False, verbose_name='Наши трейдеры?')
    self_limit = models.IntegerField(verbose_name='Суточный лимит на наших трейдеров')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Сущность группы"
        verbose_name_plural = "Сущность группы"

#ask about this
class Provider(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    group_id = models.ForeignKey(Group, on_delete=models.CASCADE, verbose_name='Группа')

    provider_params = models.JSONField(verbose_name="Параметры запроса", blank=True, null=True)
    status = models.BooleanField(default=False, verbose_name='Активно?')
    day_limit = models.IntegerField(verbose_name='Дневной лимит')

    deposit_status = models.BooleanField(default=False, verbose_name='Статус депозита')
    withdraw_status = models.BooleanField(default=False, verbose_name='Статус вывода')

    referal_id = models.CharField(max_length=255, blank=True, null=True, verbose_name='ID реферала')

    min_dep_amount = models.FloatField(default=.00, verbose_name="Минимальный депозит")
    max_dep_amount = models.FloatField(default=.00, verbose_name="Максимальный депозит")

    max_with_amount = models.FloatField(default=.00, verbose_name='Максимальный вывод')
    min_with_amount = models.FloatField(default=.00, verbose_name='Минимальный вывод')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Сущность провайдера"
        verbose_name_plural = "Сущность провайдера"
