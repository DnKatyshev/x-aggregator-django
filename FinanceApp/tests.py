from FinanceApp.models import Orders
from AppealsApp.models import Appeal
from OwnerApp.models import Owner


# pending -> ...


def test_order_pending(order):
    order.pending()
    assert order.status == Orders.Status.PENDING
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)
    assert order.trader.frozen_balance == (order.outgoing_amount + order.commission)


def test_order_pending_to_completed(order, owner):
    order.pending()
    order.completed()
    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner


def test_order_pending_to_cancelled(order):
    order.pending()
    order.canceled()
    assert order.status == Orders.Status.CANCELED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == 0
    assert order.merchant.balance == 0


def test_balance_stays_the_same_if_resave_pending_order_with_same_status(order):
    order.pending()
    order.pending()
    assert order.status == Orders.Status.PENDING
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)
    assert order.trader.frozen_balance == (order.outgoing_amount + order.commission)


def test_order_pending_to_dispute(user, order):
    order.pending()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    assert order.status == Orders.Status.PENDING
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)
    assert order.trader.frozen_balance == (order.outgoing_amount + order.commission)
    assert order.merchant.balance == 0


# completed -> ...


def test_completed_to_dispute(user, order):
    order.pending()
    order.completed()
    Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount


def test_completed_to_cancelled(user, order):
    order.pending()
    order.completed()
    order.canceled()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount


def test_completed_to_pending(user, order):
    order.pending()
    order.completed()
    order.pending()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount


# canceled -> ...


def test_cancelled_to_dispute(user, order):
    order.pending()
    order.canceled()
    Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    assert order.status == Orders.Status.DISPUTE
    assert order.trader.frozen_balance == order.outgoing_amount + order.commission
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)


def test_cancelled_to_completed(user, order):
    order.pending()
    order.canceled()
    order.completed()
    assert order.status == Orders.Status.CANCELED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == 0
    assert order.merchant.balance == 0


def test_cancelled_to_pending(user, order):
    order.pending()
    order.canceled()
    order.pending()
    assert order.status == Orders.Status.CANCELED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == 0
    assert order.merchant.balance == 0


# dispute -> ...


def test_dispute_to_completed(user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    appeal.status = Appeal.Status.APPROVED
    appeal.save()

    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner


def test_create_dispute_with_approved_status(user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount, status=Appeal.Status.APPROVED)

    order.refresh_from_db()
    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner


def test_approve_dispute_with_sum_more_than_og(user, order, owner):
    order.pending()
    order.canceled()
    og_outgoing_amount = order.outgoing_amount
    og_commission = order.commission
    og_commission_owner = order.commission_owner
    og_commission_trader = order.commission_trader
    appeal = Appeal.objects.create(order=order, user=user, sum=1250, status=Appeal.Status.APPROVED)
    order.refresh_from_db()
    diff = (og_outgoing_amount + og_commission) - (order.outgoing_amount + order.commission)
    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner
    assert order.outgoing_amount > og_outgoing_amount
    assert order.commission > og_commission
    assert order.commission_trader > og_commission_trader
    assert order.commission_owner > og_commission_owner


def test_approve_dispute_with_sum_less_than_og(user, order, owner):
    order.pending()
    order.canceled()
    og_outgoing_amount = order.outgoing_amount
    og_commission = order.commission
    og_commission_owner = order.commission_owner
    og_commission_trader = order.commission_trader
    appeal = Appeal.objects.create(order=order, user=user, sum=650, status=Appeal.Status.APPROVED)

    order.refresh_from_db()
    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner
    assert order.outgoing_amount < og_outgoing_amount
    assert order.commission < og_commission
    assert order.commission_trader < og_commission_trader
    assert order.commission_owner < og_commission_owner


def test_approve_dispute_with_changed_sum(user, order, owner):
    order.pending()
    order.canceled()
    og_outgoing_amount = order.outgoing_amount
    og_commission = order.commission
    og_commission_owner = order.commission_owner
    og_commission_trader = order.commission_trader
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    appeal.sum = 888
    appeal.status = Appeal.Status.APPROVED
    appeal.save()

    order.refresh_from_db()
    owner.refresh_from_db()
    assert order.status == Orders.Status.COMPLETED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission) + order.commission_trader
    assert order.merchant.balance == order.outgoing_amount
    assert owner.balance == order.commission_owner
    assert order.outgoing_amount < og_outgoing_amount
    assert order.commission < og_commission
    assert order.commission_trader < og_commission_trader
    assert order.commission_owner < og_commission_owner


def test_dispute_to_cancelled(user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    appeal.status = Appeal.Status.CANCELLED
    appeal.save()

    owner.refresh_from_db()
    assert order.status == Orders.Status.CANCELED
    assert order.trader.frozen_balance == 0
    assert order.trader.balance == 0
    assert order.merchant.balance == 0
    assert owner.balance == 0


def test_dispute_to_pending(user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    order.pending()

    owner.refresh_from_db()
    assert order.status == Orders.Status.DISPUTE
    assert order.trader.frozen_balance == order.outgoing_amount + order.commission
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)


def test_dispute_double_save(user, order, owner):
    order.pending()
    order.canceled()
    appeal = Appeal.objects.create(order=order, user=user, sum=order.incoming_amount)
    order.dispute()

    owner.refresh_from_db()
    assert order.status == Orders.Status.DISPUTE
    assert order.trader.frozen_balance == order.outgoing_amount + order.commission
    assert order.trader.balance == -1 * (order.outgoing_amount + order.commission)
