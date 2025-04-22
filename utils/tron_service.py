import httpx
from tronpy import Tron
from tronpy.providers import HTTPProvider
from datetime import datetime, timezone


def check_wallet_deposit(
    wallet_address, expected_amount, deposit_created_at, min_confirmations=3
):
    """
    Функция для проверки пополнения кошелька в сети Tron (для USDT) через TronGrid API с логированием.
    Добавлена фильтрация транзакций по таймштампу — учитываем только те, что после создания депозита.

    :param wallet_address: Адрес кошелька, который нужно проверить.
    :param expected_amount: Ожидаемая сумма, которая должна поступить (в USDT).
    :param deposit_created_at: datetime — время создания депозита (timezone-aware).
    :param min_confirmations: Минимальное количество подтверждений для транзакции.
    :return: True, если найдена транзакция с указанной суммой, нужным числом подтверждений и таймштампом >= deposit_created_at, иначе False.
    """
    print("Создаём клиента Tron через TronGrid API Key...")
    client = Tron(HTTPProvider(api_key="c18c867b-e173-476c-9e41-5a4b45fa19e3"))

    api_url = f"https://api.trongrid.io/v1/accounts/{wallet_address}/transactions/trc20"
    params = {"limit": 200, "only_confirmed": True}
    print(f"Запрос к {api_url} с параметрами {params}")

    try:
        with httpx.Client(timeout=10.0) as h_client:
            response = h_client.post(api_url, params=params)
            response.raise_for_status()
            print("Ответ от TronGrid API получен, статус:", response.status_code)
            if response.status_code != 200:
                print(f"Ошибка API TronGrid: статус {response.status_code}")
                return False

        data = response.json()
        transactions = data.get("data", [])
        print(f"Найдено транзакций: {len(transactions)}")
        if not transactions:
            print("Транзакций не найдено.")
            return False

        try:
            latest_block = client.get_latest_block_number()
            print(f"Последний номер блока: {latest_block}")
        except Exception as e:
            print(
                f"Ошибка при получении последнего номера блока. Проверьте API ключ. Детали ошибки: {e}"
            )
            return False

        for tx in transactions:
            tx_id = tx.get("transaction_id")
            print(f"\nПроверка транзакции: {tx_id}")

            try:
                # Получаем сумму транзакции и конвертируем из Sun в USDT
                tx_amount_sun = int(tx.get("value", 0))
                tx_amount = tx_amount_sun / 1_000_000
            except (TypeError, ValueError):
                print("Ошибка при преобразовании суммы транзакции.")
                continue
        with httpx.Client(timeout=10.0) as h_client:
            response = h_client.post(api_url, params=params)
            print("Статус ответа:", response.status_code)
            response.raise_for_status()
    except Exception as e:
        print(f"Ошибка API TronGrid: {e}")
        return False

    data = response.json().get("data", [])
    print(f"Найдено транзакций: {len(data)}")
    if not data:
        return False

    try:
        latest_block = client.get_latest_block_number()
        print("Последний блок:", latest_block)
    except Exception as e:
        print(f"Не удалось получить номер последнего блока: {e}")
        return False

    for tx in data:
        tx_id = tx.get("transaction_id")
        print(f"\nОбработка TX {tx_id}")

        # 1) Фильтрация по таймштампу
        ts_ms = tx.get("block_timestamp") or tx.get("timestamp")
        if ts_ms:
            tx_time = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
            print("Время TX:", tx_time.isoformat())
            if tx_time < deposit_created_at:
                print("— пропускаем, до создания депозита")
                continue

        # 2) Сумма
        try:
            amount = int(tx.get("value", 0)) / 1_000_000
        except Exception:
            print("Ошибка парсинга суммы")
            continue

        # 3) Блок и подтверждения
        block_num = int(tx.get("block", 0))
        if block_num == 0:
            try:
                info = client.get_transaction_info(tx_id)
                block_num = int(info.get("blockNumber", 0))
            except Exception as e:
                print(f"Не удалось получить инфо по транзакции: {e}")
                continue

        confirmations = (latest_block - block_num + 1) if block_num else 0

        print(f"Сумма: {amount}, подтверждений: {confirmations}")
        # 4) Проверка всех условий
        if (
            abs(round(amount, 4) - round(expected_amount, 4)) < 0.0001
            and confirmations >= min_confirmations
        ):
            print("— найдена нужная транзакция")
            return True

    print("— подходящая транзакция не найдена")
    return False
