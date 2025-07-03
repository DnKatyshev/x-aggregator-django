import string

# Настройки для base36
BASE36 = string.digits + string.ascii_uppercase
SUFFIX_LENGTH = 8  # длина метки


def to_base36(n: int, length: int = SUFFIX_LENGTH) -> str:
    """
    Кодирует число n в base36 строку фиксированной длины.
    Если n слишком велико — берёт n % (36**length).
    """
    n = n % (36 ** length)
    s = ""
    for _ in range(length):
        s = BASE36[n % 36] + s
        n //= 36
    return s


def generate_invid(original_invid: str, timestamp: int) -> str:
    """
    Формируем новый invid:
      1) Префикс 'O' если timestamp начинается на '1', иначе 'X'
      2) Сам original_invid
      3) 8-символьная base36-метка от timestamp
    """
    ts_str = str(timestamp)
    prefix = 'O' if ts_str.startswith('1') else 'X'
    suffix = to_base36(timestamp)
    return prefix + original_invid + suffix

