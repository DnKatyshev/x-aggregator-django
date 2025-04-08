from tronpy import Tron
from tronpy.exceptions import TronError

def check_wallet_deposit(wallet_address, expected_amount):
    """
    Функция для проверки пополнения кошелька в сети Tron.

    :param wallet_address: Адрес кошелька, который нужно проверить.
    :param expected_amount: Ожидаемая сумма, которая должна поступить (в TRX).
    :return: True, если найдена транзакция с указанной суммой, иначе False.
    """
    # Инициализируем клиент для подключения к сети Tron.
    tron = Tron()
    
    try:
        # Получаем список последних транзакций для указанного кошелька.
        # Внимание: метод get_account_transactions возвращает список транзакций.
        transactions = tron.get_account_transactions(wallet_address)
        
        # Перебираем полученные транзакции.
        for tx in transactions:
            # Проверяем, что тип транзакции — перевод (transfer).
            # В API tronpy поля могут отличаться, здесь предполагаем, что сумма перевода лежит в поле 'value'.
            if tx.get('type') == 'transfer':
                # Приводим значение суммы к float и сравниваем с ожидаемой суммой.
                amount = float(tx.get('value', 0))
                if amount >= expected_amount:
                    print(f"Найдена транзакция: {tx}")
                    return True
        
        # Если ни одна транзакция не удовлетворяет условию — возвращаем False.
        return False

    except TronError as e:
        # Обработка ошибок при вызове API Tron.
        print(f"Ошибка при вызове API Tron: {e}")
        return False

# # Пример запуска функции (для тестирования):
# if __name__ == '__main__':
#     test_wallet = "TXXXXXXXXXXXXXXXXXXXXXXXXXX"  # замените на реальный адрес кошелька
#     test_amount = 100.0  # ожидаемая сумма в TRX
#     result = check_wallet_deposit(test_wallet, test_amount)
#     print("Результат проверки:", result)
