import pytest
from FinanceApp.models import BalanceOperation, Orders
from AppealsApp.models import Appeal
from .utils.order_payment_utils import round4


def test_balance_operations_on_pending(second_user, order):
    order.pending()
    total_trader_deduction = order.outgoing_amount + order.commission

    assert order.balance_operations.count() == 2
    first_balance_operation = order.balance_operations.first()
    second_balance_operation = order.balance_operations.last()

    assert first_balance_operation.type == BalanceOperation.Type.TRADER_BALANCE_WITHDRAW
    assert first_balance_operation.user == second_user
    assert first_balance_operation.sum == round4(total_trader_deduction)
    assert first_balance_operation.amount_before == round4(order.trader.balance + total_trader_deduction)
    assert first_balance_operation.amount_after == round4(order.trader.balance)

    assert second_balance_operation.type == BalanceOperation.Type.BALANCE_FREEZE
    assert second_balance_operation.user == second_user
    assert second_balance_operation.sum == round4(total_trader_deduction)
    assert second_balance_operation.amount_before == round4(order.trader.frozen_balance - total_trader_deduction)
    assert second_balance_operation.amount_after == round4(order.trader.frozen_balance)


def test_balance_operations_on_pending_to_completed(user, second_user, order, owner):
    order.pending()
    order.completed()
    total_trader_deduction = order.outgoing_amount + order.commission

    assert order.balance_operations.count() == 6
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[2].type == BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW
    assert balance_operations[2].user == second_user
    assert balance_operations[2].sum == round4(total_trader_deduction)
    assert balance_operations[2].amount_before == round4(order.trader.frozen_balance + total_trader_deduction)
    assert balance_operations[2].amount_after == round4(order.trader.frozen_balance)

    assert balance_operations[3].type == BalanceOperation.Type.TRADER_REWARD
    assert balance_operations[3].user == second_user
    assert balance_operations[3].sum == round4(order.commission_trader)
    assert balance_operations[3].amount_before == round4(order.trader.balance - order.commission_trader)
    assert balance_operations[3].amount_after == round4(order.trader.balance)

    assert balance_operations[4].type == BalanceOperation.Type.MERCHANT_DEPOSIT
    assert balance_operations[4].user == user
    assert balance_operations[4].sum == round4(order.outgoing_amount)
    assert balance_operations[4].amount_before == round4(order.merchant.balance - order.outgoing_amount)
    assert balance_operations[4].amount_after == round4(order.merchant.balance)

    owner.refresh_from_db()
    assert balance_operations[5].type == BalanceOperation.Type.OWNER_REWARD
    assert balance_operations[5].user == owner.user_account
    assert balance_operations[5].sum == round4(order.commission_owner)
    assert balance_operations[5].amount_before == round4(owner.balance - order.commission_owner)
    assert balance_operations[5].amount_after == round4(owner.balance)


def test_balance_operations_on_pending_to_cancelled(user, second_user, order, owner):
    order.pending()
    order.canceled()
    total_trader_deduction = order.outgoing_amount + order.commission

    assert order.balance_operations.count() == 4
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[2].type == BalanceOperation.Type.FROZEN_BALANCE_REFUND
    assert balance_operations[2].user == second_user
    assert balance_operations[2].sum == round4(total_trader_deduction)
    assert balance_operations[2].amount_before == round4(order.trader.frozen_balance + total_trader_deduction)
    assert balance_operations[2].amount_after == round4(order.trader.frozen_balance)

    assert balance_operations[3].type == BalanceOperation.Type.TRADER_DEPOSIT
    assert balance_operations[3].user == second_user
    assert balance_operations[3].sum == round4(total_trader_deduction)
    assert balance_operations[3].amount_before == round4(order.trader.balance - total_trader_deduction)
    assert balance_operations[3].amount_after == round4(order.trader.balance)


def test_balance_operations_on_cancelled_dispute(user, second_user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    total_trader_deduction = order.outgoing_amount + order.commission

    assert order.balance_operations.count() == 6
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[4].type == BalanceOperation.Type.TRADER_BALANCE_WITHDRAW
    assert balance_operations[4].user == second_user
    assert balance_operations[4].sum == round4(total_trader_deduction)
    assert balance_operations[4].amount_before == round4(order.trader.balance + total_trader_deduction)
    assert balance_operations[4].amount_after == round4(order.trader.balance)

    assert balance_operations[5].type == BalanceOperation.Type.BALANCE_FREEZE
    assert balance_operations[5].user == second_user
    assert balance_operations[5].sum == round4(total_trader_deduction)
    assert balance_operations[5].amount_before == round4(order.trader.frozen_balance - total_trader_deduction)
    assert balance_operations[5].amount_after == round4(order.trader.frozen_balance)


def test_balance_operations_on_dispute_to_complete(user, second_user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    appeal.status = Appeal.Status.APPROVED
    appeal.save()

    total_trader_deduction = order.outgoing_amount + order.commission
    assert order.status == Orders.Status.COMPLETED
    assert order.balance_operations.count() == 10
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[6].type == BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW
    assert balance_operations[6].user == second_user
    assert balance_operations[6].sum == round4(total_trader_deduction)
    assert balance_operations[6].amount_before == round4(order.trader.frozen_balance + total_trader_deduction)
    assert balance_operations[6].amount_after == round4(order.trader.frozen_balance)

    assert balance_operations[7].type == BalanceOperation.Type.TRADER_REWARD
    assert balance_operations[7].user == second_user
    assert balance_operations[7].sum == round4(order.commission_trader)
    assert balance_operations[7].amount_before == round4(order.trader.balance - order.commission_trader)
    assert balance_operations[7].amount_after == round4(order.trader.balance)

    assert balance_operations[8].type == BalanceOperation.Type.MERCHANT_DEPOSIT
    assert balance_operations[8].user == user
    assert balance_operations[8].sum == round4(order.outgoing_amount)
    assert balance_operations[8].amount_before == round4(order.merchant.balance - order.outgoing_amount)
    assert balance_operations[8].amount_after == round4(order.merchant.balance)

    owner.refresh_from_db()
    assert balance_operations[9].type == BalanceOperation.Type.OWNER_REWARD
    assert balance_operations[9].user == owner.user_account
    assert balance_operations[9].sum == round4(order.commission_owner)
    assert balance_operations[9].amount_before == round4(owner.balance - order.commission_owner)
    assert balance_operations[9].amount_after == round4(owner.balance)


def test_balance_operations_on_dispute_to_complete_with_sum_more_than_og(user, second_user, order, owner):
    order.pending()
    order.canceled()
    og_outgoing_amount = order.outgoing_amount
    og_commission = order.commission
    appeal = Appeal.objects.create(
        order=order,
        user=user,
        sum=1099,
    )
    og_frozen_balance = order.trader.frozen_balance
    og_balance = order.trader.balance
    appeal.status = Appeal.Status.APPROVED
    appeal.save()

    diff = (og_outgoing_amount + og_commission) - (order.outgoing_amount + order.commission)
    order.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.balance_operations.count() == 12
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[6].type == BalanceOperation.Type.BALANCE_FREEZE
    assert balance_operations[6].user == second_user
    assert balance_operations[6].sum == round4(diff)
    print(order.trader.frozen_balance)
    assert balance_operations[6].amount_before == round4(og_frozen_balance - diff)
    assert balance_operations[6].amount_after == round4(og_frozen_balance)

    assert balance_operations[7].type == BalanceOperation.Type.TRADER_BALANCE_WITHDRAW
    assert balance_operations[7].user == second_user
    assert balance_operations[7].sum == round4(diff)
    assert balance_operations[7].amount_before == round4(og_balance + diff)
    assert balance_operations[7].amount_after == round4(og_balance)


def test_balance_operations_on_dispute_to_complete_with_sum_less_than_og(user, second_user, order, owner):
    order.pending()
    og_frozen_balance = order.trader.frozen_balance
    og_balance = order.trader.balance
    order.canceled()
    og_outgoing_amount = order.outgoing_amount
    og_commission = order.commission
    appeal = Appeal.objects.create(
        order=order,
        user=user,
        sum=650,
    )
    appeal.status = Appeal.Status.APPROVED
    appeal.save()

    order.refresh_from_db()
    diff = (og_outgoing_amount + og_commission) - (order.outgoing_amount + order.commission)
    assert order.status == Orders.Status.COMPLETED
    assert order.balance_operations.count() == 12
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[6].type == BalanceOperation.Type.FROZEN_BALANCE_WITHDRAW
    assert balance_operations[6].user == second_user
    assert balance_operations[6].sum == round4(diff)
    assert balance_operations[6].amount_before == round4(og_frozen_balance)
    assert balance_operations[6].amount_after == round4(og_frozen_balance - diff)

    assert balance_operations[7].type == BalanceOperation.Type.TRADER_DEPOSIT
    assert balance_operations[7].user == second_user
    assert balance_operations[7].sum == round4(diff)
    assert balance_operations[7].amount_before == round4(og_balance)
    assert balance_operations[7].amount_after == round4(og_balance + diff)


def test_balance_operations_on_dispute_to_cancelled(user, second_user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    appeal.status = Appeal.Status.CANCELLED
    appeal.save()

    total_trader_deduction = order.outgoing_amount + order.commission
    assert order.status == Orders.Status.CANCELED
    assert order.balance_operations.count() == 8
    balance_operations = list(order.balance_operations.all())

    assert balance_operations[6].type == BalanceOperation.Type.FROZEN_BALANCE_REFUND
    assert balance_operations[6].user == second_user
    assert balance_operations[6].sum == round4(total_trader_deduction)
    assert balance_operations[6].amount_before == round4(order.trader.frozen_balance + total_trader_deduction)
    assert balance_operations[6].amount_after == round4(order.trader.frozen_balance)

    assert balance_operations[7].type == BalanceOperation.Type.TRADER_DEPOSIT
    assert balance_operations[7].user == second_user
    assert balance_operations[7].sum == round4(total_trader_deduction)
    assert balance_operations[7].amount_before == round4(order.trader.balance - total_trader_deduction)
    assert balance_operations[7].amount_after == round4(order.trader.balance)
