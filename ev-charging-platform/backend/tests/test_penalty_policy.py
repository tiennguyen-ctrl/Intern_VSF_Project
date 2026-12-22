import pytest

from app.modules.payment.penalty import PenaltyPolicy


def test_policy_keeps_the_two_fees():
    policy = PenaltyPolicy(late_cancel_fee=10_000, no_show_fee=20_000)
    assert (policy.late_cancel_fee, policy.no_show_fee) == (10_000, 20_000)


@pytest.mark.parametrize("late,no_show", [(0, 20_000), (10_000, 0), (-1, 5)])
def test_fees_must_be_positive(late, no_show):
    with pytest.raises(ValueError):
        PenaltyPolicy(late, no_show)
