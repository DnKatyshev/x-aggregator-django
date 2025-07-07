import hashlib
import os
from datetime import datetime, timezone

import requests

# === Конфигурация ===
STORE_FILE = "current_sum.txt"
DEFAULT_SUM = 1311.00

BASE_URL = "http://localhost:8000"
ENDPOINT = "/merchant/check/"
FULL_URL = f"{BASE_URL}{ENDPOINT}"

# === Утилиты для работы с файлом-суммой ===
def read_sum(store_file: str = STORE_FILE) -> float:
    """Читает предыдущую сумму из файла или возвращает DEFAULT_SUM."""
    if not os.path.exists(store_file):
        return DEFAULT_SUM

    raw = open(store_file).read().strip()
    try:
        return float(raw) if raw else DEFAULT_SUM
    except ValueError:
        return DEFAULT_SUM

def write_sum(val: float, store_file: str = STORE_FILE):
    """Записывает новую сумму в файл."""
    with open(store_file, "w") as f:
        f.write(f"{val:.2f}")

# === Генерация подписи ===
def generate_signature(sum_: str, invid: str, api_key: str, timestamp: int, merchant_id: str) -> str:
    raw = f"{sum_}:{invid}:{api_key}:{timestamp}:{merchant_id}"
    return hashlib.sha256(raw.encode()).hexdigest()

# === Получение учётных данных мерчанта ===
def get_merchant_credentials():
    # Текущая «жёсткая» версия:
    merchant_id = "f7451e0c-2248-4a90-99be-172d63cf5060"
    api_key = "b2545a396e034abd109d5dcaedbb816486a8a99ec82e878089fd19e07a283d1e"

    # В будущем можно подтягивать из БД, например (SQLAlchemy):
    # from your_app.models import Merchant
    # merchant = Merchant.query.filter_by(name="GOATXtestMerch").first()
    # merchant_id = merchant.id
    # api_key = merchant.user_account.api_key

    return merchant_id, api_key

# === Основная логика ===
def run_check(invid: str = "test") -> requests.Response:
    # 1) загрузка предыдущего значения
    current = read_sum()
    # 2) инкремент
    new_sum = current + 1
    write_sum(new_sum)

    sum_str = f"{new_sum:.2f}"
    timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)

    merchant_id, api_key = get_merchant_credentials()
    signature = generate_signature(sum_str, invid, api_key, timestamp, merchant_id)

    params = {
        "sum": sum_str,
        "invid": invid,
        "merchant_id": merchant_id,
        "timestamp": str(timestamp),
        "signature": signature,
    }

    return requests.get(FULL_URL, params=params)

# === Точка входа ===
if __name__ == "__main__":
    resp = run_check()
    print(f"Status Code: {resp.status_code}")
    try:
        print("Response JSON:", resp.json())
    except ValueError:
        print("Response Text:", resp.text)
