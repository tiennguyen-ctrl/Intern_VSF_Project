from datetime import UTC, datetime

import pytest

from app.modules.ledger.models import BANK, REVENUE, Account, NewTransfer, Transfer, TransferKind


def charge(amount: int = 100, key: str = "k") -> NewTransfer:
    return NewTransfer(TransferKind.CHARGE, key, BANK, REVENUE, amount)


def test_system_accounts_are_distinct():
    assert BANK != REVENUE


@pytest.mark.parametrize("amount", [0, -1])
def test_amount_must_be_positive(amount):
    with pytest.raises(ValueError, match="lớn hơn 0"):
        charge(amount)


def test_transfer_needs_two_different_accounts():
    with pytest.raises(ValueError, match="khác nhau"):
        NewTransfer(TransferKind.PENALTY, "k", BANK, BANK, 100)


def test_transfer_matches_only_the_request_it_was_made_from():
    done = Transfer(1, TransferKind.CHARGE, "k", BANK, REVENUE, 100, datetime.now(UTC))

    assert done.matches(charge(100))
    assert not done.matches(charge(101))
    assert not done.matches(NewTransfer(TransferKind.PENALTY, "k", BANK, REVENUE, 100))
    assert not done.matches(NewTransfer(TransferKind.CHARGE, "k", BANK, Account("system:other"), 100))
