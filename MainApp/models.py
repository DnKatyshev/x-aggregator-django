import os
from functools import partial

from django.db import models


def upload_path(instance, filename, folder=None):
    filename_base, ext = os.path.splitext(filename)
    code = instance.name if hasattr(instance, "name") else instance.code if hasattr(instance, "code") else instance.id
    return os.path.join(folder, f"{code}{ext}")


upload_path_assets = partial(upload_path, folder="assets")


class Assets(models.Model):
    class Group(models.TextChoices):
        FIAT = "fiat"
        STABLE = "stable"
        CRYPTO = "base crypto"
        DEFI = "de-fi"
        GAMEFI = "game-fi"

    name = models.CharField(max_length=32, verbose_name="Название", help_text="Пример: Рубль")
    code = models.CharField(max_length=12, unique=True, verbose_name="Код актива", help_text="Пример: RUB")
    readable = models.CharField(
        max_length=12,
        blank=True,
        null=True,
        verbose_name="Символ",
        help_text="Пример: ₽",
    )
    logo = models.ImageField(
        upload_to=upload_path_assets,
        blank=True,
        null=True,
        verbose_name="Логотип актива",
    )
    accuracy = models.SmallIntegerField(
        default=2,
        verbose_name="Точность",
        help_text="Количество символов после запятой",
    )
    group = models.CharField(
        max_length=12,
        choices=Group.choices,
        default=Group.FIAT,
        verbose_name="Группа актива",
    )

    class Meta:
        verbose_name = "Актив"
        verbose_name_plural = "Активы"

    def __str__(self):
        return f"{self.name}-{self.readable}"


upload_path_countries = partial(upload_path, folder="countries")


class Countries(models.Model):
    name = models.CharField(max_length=32, verbose_name="Название")
    code = models.CharField(max_length=3, unique=True, verbose_name="Код (3-буквенный)")
    tel_code = models.CharField(max_length=12, verbose_name="Маска телефона", blank=True, null=True)
    flag = models.ImageField(
        upload_to=upload_path_countries,
        blank=True,
        null=True,
        verbose_name="Флаг страны",
    )
    default_asset = models.ForeignKey(
        Assets,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        verbose_name="Основной актив в стране",
    )

    class Meta:
        verbose_name = "Страна"
        verbose_name_plural = "Страны"

    def __str__(self):
        return f"{self.name}"


upload_path_banks = partial(upload_path, folder="banks")


class Banks(models.Model):
    name = models.CharField(max_length=32, verbose_name="Название")
    code = models.CharField(max_length=16, unique=True, verbose_name="Код банка")
    code_nspk = models.CharField(max_length=12, verbose_name="Код НСПК", blank=True, null=True)
    logo = models.ImageField(upload_to=upload_path_banks, blank=True, null=True, verbose_name="Логотип")
    country = models.ForeignKey(Countries, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Страна")

    class Meta:
        verbose_name = "Банк"
        verbose_name_plural = "Банки"

    def __str__(self):
        return f"{self.name}"


class Way(models.Model):
    name = models.CharField(max_length=32, verbose_name="Название способа перевода")
    code = models.CharField(max_length=16, unique=True, verbose_name="Код способа перевода")

    class Meta:
        verbose_name = "Способ перевода"
        verbose_name_plural = "Способы переводов"

    def __str__(self):
        return f"{self.name}"


class Currencies(models.Model):
    name = models.CharField(max_length=32, verbose_name="Название")
    code = models.CharField(max_length=32, unique=True, verbose_name="Код")
    asset = models.ForeignKey(Assets, on_delete=models.CASCADE, verbose_name="Актив")
    bank = models.ForeignKey(Banks, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Банк")
    # Можно указать сеть в которой проходит обмен (TRC20, ERC20, TON)

    class Meta:
        verbose_name = "Валюта"
        verbose_name_plural = "Валюты"

    def __str__(self):
        return f"{self.name}"


class Symbols(models.Model):
    code = models.CharField(max_length=12, unique=True, verbose_name="Код символа")
    left = models.ForeignKey(
        Assets,
        on_delete=models.CASCADE,
        verbose_name="Левый актив",
        related_name="left",
    )
    right = models.ForeignKey(
        Assets,
        on_delete=models.CASCADE,
        verbose_name="Правый актив",
        related_name="right",
    )

    class Meta:
        verbose_name = "Символ"
        verbose_name_plural = "Символы"

    def __str__(self):
        return f"{self.code}"


class Directions(models.Model):
    give_away = models.ForeignKey(
        Currencies,
        on_delete=models.CASCADE,
        verbose_name="Валюта ввода",
        related_name="give_away",
    )
    receive = models.ForeignKey(
        Currencies,
        on_delete=models.CASCADE,
        verbose_name="Валюта вывода",
        related_name="receive",
    )
    symbol = models.ForeignKey(Symbols, on_delete=models.CASCADE, verbose_name="Биржевой символ")

    class Meta:
        verbose_name = "Направление"
        verbose_name_plural = "Направления"

    def __str__(self):
        return f"{self.give_away.name} 🡆 {self.receive.name}"


upload_path_stock_markets = partial(upload_path, folder="stock_markets")


class StockMarkets(models.Model):
    name = models.CharField(max_length=32, verbose_name="Название")
    symbols = models.ManyToManyField(
        Symbols,
        blank=True,
        verbose_name="Символы",
        help_text="Символы используемые на этой бирже",
    )
    logo = models.ImageField(
        upload_to=upload_path_stock_markets,
        blank=True,
        null=True,
        verbose_name="Логотип биржи",
    )

    class Meta:
        verbose_name = "Биржа"
        verbose_name_plural = "Биржи"

    def __str__(self):
        return f"{self.name}"
