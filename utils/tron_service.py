from tronpy import Tron
from tronpy.exceptions import TronError

def check_wallet_deposit(wallet_address, expected_amount, min_confirmations=3):
    """
    Функция для проверки пополнения кошелька в сети Tron (для USDT).

    :param wallet_address: Адрес кошелька, который нужно проверить.
    :param expected_amount: Ожидаемая сумма, которая должна поступить (в USDT).
    :param min_confirmations: Минимальное количество подтверждений для транзакции.
    :return: True, если найдена транзакция с указанной суммой и количеством подтверждений, иначе False.
    """
    tron = Tron()

    try:
        # Получаем последний номер блока
        latest_block = tron.get_latest_block_number()
        print(f"Последний номер блока: {latest_block}")  # Логируем номер последнего блока

        # Проверяем транзакции в последних блоках
        for block_number in range(latest_block, latest_block - 10, -1):  # Проверяем последние 10 блоков
            print(f"Проверка блока: {block_number}")  # Логируем проверяемый блок
            block = tron.get_block(block_number)
            transactions = block.get('transactions', [])
            print(f"Найдено транзакций в блоке {block_number}: {len(transactions)}")  # Логируем количество транзакций в блоке

            for tx in transactions:
                # Логируем информацию о транзакции
                print(f"Проверка транзакции: {tx.get('txID')}")
                
                if tx.get('raw_data', {}).get('contract', [{}])[0].get('type') == 'TriggerSmartContract':
                    contract = tx.get('raw_data', {}).get('contract', [{}])[0]
                    parameter_value = contract.get('parameter', {}).get('value', {})
                    
                    # Логируем информацию о контракте и параметрах
                    print(f"Контракт: {parameter_value.get('contract_address')}")
                    print(f"Сумма транзакции: {parameter_value.get('amount', 0)}")

                    if parameter_value.get('contract_address') == 'USDT_CONTRACT_ADDRESS':  # Указываем адрес контракта USDT
                        try:
                            amount = float(parameter_value.get('amount', 0))
                        except (TypeError, ValueError):
                            print("Ошибка при получении суммы транзакции.")  # Логируем ошибку при получении суммы
                            continue  # Если не удалось получить сумму, пропускаем транзакцию

                        # Получаем номер блока, в котором записана транзакция
                        block_number = tx.get('blockNumber')
                        confirmations = latest_block - block_number + 1 if block_number is not None else 0
                        print(f"Количество подтверждений: {confirmations}")  # Логируем количество подтверждений

                        # Если сумма совпадает и количество подтверждений удовлетворяет условию
                        if amount == expected_amount and confirmations >= min_confirmations:
                            print(f"Найдена транзакция: {tx}")  # Логируем найденную транзакцию
                            return True

        return False  # Если ни одна транзакция не соответствует условиям

    except Exception as e:
        print(f"Ошибка при вызове API Tron: {e}")  # Логируем ошибку при вызове API
        return False


# # Пример запуска функции (для тестирования):
# if __name__ == '__main__':
#     test_wallet = "TXXXXXXXXXXXXXXXXXXXXXXXXXX"  # замените на реальный адрес кошелька
#     test_amount = 100.0  # ожидаемая сумма в TRX
#     result = check_wallet_deposit(test_wallet, test_amount)
#     print("Результат проверки:", result)
