import hashlib
import os
import time
from datetime import datetime, timezone

import requests

STORE_FILE   = "current_sum.txt"
DEFAULT_SUM  = 1311.00

# === Настройки ===
BASE_URL = "http://localhost:8000"
ENDPOINT = "/merchant/check/"
FULL_URL = f"{BASE_URL}{ENDPOINT}"

def read_sum() -> float:
    if not os.path.exists(STORE_FILE):
        return DEFAULT_SUM

    raw = open(STORE_FILE).read().strip()
    try:
        return float(raw) if raw else DEFAULT_SUM
    except ValueError:
        # file corrupted or non‑numeric
        return DEFAULT_SUM

def write_sum(val: float):
    with open(STORE_FILE, "w") as f:
        f.write(f"{val:.2f}")

# 1) загрузка предыдущего значения (или дефолта)
current = read_sum()
# 2) инкремент
new_sum = current + 1
# 3) сохранить обратно
write_sum(new_sum)
# 4) использовать по коду
sum_ = f"{new_sum:.2f}"
# === Тестовые данные ===
# sum_ = f"{float(sum_) + 1:.2f}"
invid = "test"
merchant_id = "f7451e0c-2248-4a90-99be-172d63cf5060"
api_key = "b2545a396e034abd109d5dcaedbb816486a8a99ec82e878089fd19e07a283d1e"  # ключ от Merchant.user_account.api_key

# === Timestamp (UTC в миллисекундах) ===
timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)
print(f"Current timestamp (UTC in milliseconds): {timestamp}")
# === Формируем подпись ===
raw_string = f"{sum_}:{invid}:{api_key}:{timestamp}:{merchant_id}"
signature = hashlib.sha256(raw_string.encode()).hexdigest()

FULL_URL = f"{BASE_URL}{ENDPOINT}?sum={sum_}&invid={invid}&merchant_id={merchant_id}&timestamp={timestamp}&signature={signature}"
print("Final signed URL:")
print(FULL_URL)

# === Параметры GET-запроса ===
params = {
    "sum": sum_,
    "invid": invid,
    "merchant_id": merchant_id,
    "timestamp": str(timestamp),
    "signature": signature,
}

# === Отправляем запрос ===
response = requests.get(FULL_URL, params=params)

# === Выводим результат ===
print(f"Status Code: {response.status_code}")
print("Response:")
print(response.json())
