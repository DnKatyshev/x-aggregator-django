import httpx
from tronpy import Tron
from tronpy.providers import HTTPProvider

def check_wallet_deposit(wallet_address, expected_amount, min_confirmations=3):
    """
    Функция для проверки пополнения кошелька в сети Tron (для USDT) через TronGrid API с логированием.
    
    :param wallet_address: Адрес кошелька, который нужно проверить.
    :param expected_amount: Ожидаемая сумма, которая должна поступить (в USDT).
    :param min_confirmations: Минимальное количество подтверждений для транзакции.
    :return: True, если найдена транзакция с указанной суммой и нужным числом подтверждений, иначе False.
    """
    print("Используем TronGrid API Key для создания клиента Tron...")
    client = Tron(HTTPProvider(api_key="c18c867b-e173-476c-9e41-5a4b45fa19e3"))
    
    api_url = f"https://api.trongrid.io/v1/accounts/{wallet_address}/transactions/trc20"
    params = {
        'limit': 200,
        'only_confirmed': True,
    }
    
    print(f"Формируем запрос к TronGrid API для адреса: {wallet_address}")
    print(f"URL запроса: {api_url}")
    print("Параметры запроса:", params)
    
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
            print(f"Ошибка при получении последнего номера блока. Проверьте API ключ. Детали ошибки: {e}")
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

            # Пробуем получить номер блока из ответа API
            tx_block_number = int(tx.get("block", 0))
            # Если номер блока равен 0, запрашиваем информацию о транзакции через Tronpy
            if tx_block_number == 0:
                print("Номер блока транзакции равен 0, пытаемся получить информацию через get_transaction_info...")
                try:
                    tx_info = client.get_transaction_info(tx_id)
                    tx_block_number = int(tx_info.get("blockNumber", 0))
                    print(f"Получен номер блока через get_transaction_info: {tx_block_number}")
                except Exception as e:
                    print(f"Ошибка при получении информации о транзакции: {e}")
                    continue

            confirmations = latest_block - tx_block_number + 1 if tx_block_number else 0
            print(f"Сумма транзакции: {tx_amount} USDT")
            print(f"Номер блока транзакции: {tx_block_number}")
            print(f"Подтверждений: {confirmations}")
            
            # Сравнение сумм с учетом округления до 4 знаков после запятой
            if abs(round(tx_amount, 4) - round(expected_amount, 4)) < 0.0001 and confirmations >= min_confirmations:
                print(f"Найдена нужная транзакция: {tx}")
                return True
        
        print("Подходящая транзакция не найдена среди полученных данных.")
        return False
    
    except Exception as e:
        print(f"Ошибка при вызове API TronGrid: {e}")
        return False
