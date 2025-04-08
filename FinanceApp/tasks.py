from celery import shared_task
from django.db import transaction
from .models import Deposit
from utils.tron_service import check_wallet_deposit

@shared_task
def check_deposit_payments():
    """
    Celery-задача, которая раз в минуту проверяет пополнения кошельков трейдеров.
    
    Ищет все депозиты со статусом 'не оплачен' и проверяет, поступила ли соответствующая сумма.
    При обнаружении пополнения статус депозита обновляется на 'оплачен'.
    """
    deposits = Deposit.objects.filter(status='not_paid')
    for deposit in deposits:
        if check_wallet_deposit(deposit.wallet_address, deposit.amount):
            deposit.status = 'paid'
            deposit.save()
            print(f"Пополнение найдено и статус обновлен для депозита ID: {deposit.id}")


def simulate_tron_deposit_check(wallet_address, expected_amount):
    """
    Симуляция проверки поступления средств.
    В реальной интеграции нужно подключаться к TRON API для проверки транзакций.
    Здесь возвращается True случайным образом для демонстрации.
    """
    import random
    return random.choice([False, False, True])  # шанс получения средств


@shared_task(bind=True)
def check_deposit_task(self, deposit_id):
    try:
        deposit = Deposit.objects.select_related('trader').get(id=deposit_id)

        # Если депозит уже подтверждён, задачу завершить
        if deposit.status:
            return

        # Проверка поступления средств (симуляция)
        funds_arrived = simulate_tron_deposit_check(deposit.target_wallet, deposit.amount)

        if funds_arrived:
            with transaction.atomic():
                deposit.status = True
                deposit.save()
                # Начисление средств на баланс трейдера
                trader = deposit.trader
                trader.balance += deposit.amount
                trader.save()
        else:
            # Если средства не поступили, повторяем проверку через 3 секунды
            check_deposit_task.apply_async(args=[deposit_id], countdown=3)

    except Deposit.DoesNotExist:
        # Если запись депозита удалена – задача завершается
        return
    except Exception as e:
        # Повтор задачи при возникновении исключения (макс. 5 попыток, можно настроить)
        raise self.retry(exc=e, countdown=3, max_retries=5)
