from MainApp.models import Banks, Countries, Currencies, Directions, Symbols
from TraderApp.integrations.xpayments import XPayments
import phonenumbers


def update_banks():
    xp_banks = XPayments().get_banks()
    not_created_currencies = []
    usdt = Currencies.objects.get(code="usdt_trc20")
    for xp_bank in xp_banks:
        code = xp_bank["code"] if xp_bank["code"] != "sberbank" else "sber"
        name = xp_bank["name"]
        code_nspk = xp_bank.get("code_nspk") or None
        country_data = xp_bank.get("country", {}) or {}
        country_code = country_data.get("code")
        country_name = country_data.get("name")
        country_tel_code = country_data.get("phone_mask")
        country = None
        if country_code:
            country, _ = Countries.objects.get_or_create(
                code=country_code,
                defaults={
                    "name": country_name,
                    "tel_code": country_tel_code,
                },
            )
        bank, created = Banks.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "code_nspk": code_nspk,
                "country": country,
            },
        )
        if country and country.default_asset:
            asset = country.default_asset
            currency_code = f"{bank.code}_{asset.code.lower()}"
            display_name = f"{bank.name.title()}_{asset.name.title()}"
            currency, _ = Currencies.objects.get_or_create(
                code=currency_code,
                defaults={
                    "name": display_name,
                    "asset": asset,
                    "bank": bank,
                },
            )
        else:
            not_created_currencies.append(bank.code)
            continue
        sym_code = f"{currency.asset.code}{usdt.asset.code}"
        rev_sym_code = f"{usdt.asset.code}{currency.asset.code}"
        symbol = Symbols.objects.filter(code=sym_code).first()
        rev_symbol = Symbols.objects.filter(code=rev_sym_code).first()
        Directions.objects.get_or_create(give_away=currency, receive=usdt, symbol=symbol)
        Directions.objects.get_or_create(give_away=usdt, receive=currency, symbol=rev_symbol)
    if not_created_currencies:
        print(
            "Не удалось создать валюты для банков (нет default_asset у страны): %s",
            ", ".join(not_created_currencies),
        )


def is_phone_number(number):
    if not number.startswith("+"):
        number = "+" + number

    try:
        number = phonenumbers.parse(number, None)
        return phonenumbers.is_possible_number(number) and phonenumbers.is_valid_number(number)
    except phonenumbers.NumberParseException:
        return False
