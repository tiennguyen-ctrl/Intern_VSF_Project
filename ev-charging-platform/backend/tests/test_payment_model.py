from datetime import UTC, datetime

import pytest

from app.modules.ledger.models import TransferKind
from app.modules.payment.models import NewPaymentOrder, OrderStatus, PaymentOrder

EXPIRES = datetime(2026, 12, 22, 12, tzinfo=UTC)


def new_order(**changes) -> NewPaymentOrder:
    fields = {"user_id": 1, "kind": TransferKind.PENALTY, "amount": 10_000, "source_key": "reservation:5",
              "expires_at": EXPIRES} | changes
    return NewPaymentOrder(**fields)


@pytest.mark.parametrize("amount", [0, -1])
def test_amount_must_be_positive(amount):
    with pytest.raises(ValueError):
        new_order(amount=amount)


@pytest.mark.parametrize("source_key", ["", "   "])
def test_order_needs_a_source_key(source_key):
    with pytest.raises(ValueError):
        new_order(source_key=source_key)


def stored(**changes) -> PaymentOrder:
    fields = {"id": 1, "user_id": 1, "kind": TransferKind.PENALTY, "amount": 10_000, "source_key": "reservation:5",
              "expires_at": EXPIRES, "status": OrderStatus.PENDING, "reference": "EV1"} | changes
    return PaymentOrder(**fields)


def test_stored_order_matches_the_same_request_only():
    assert stored().matches(new_order())
    for different in ({"user_id": 2}, {"kind": TransferKind.CHARGE}, {"amount": 20_000}):
        assert not stored().matches(new_order(**different))
