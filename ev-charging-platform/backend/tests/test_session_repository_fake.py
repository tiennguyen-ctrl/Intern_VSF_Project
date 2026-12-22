import asyncio
from datetime import UTC, datetime

import pytest

from app.modules.session.errors import UnknownTransactionError
from app.modules.session.models import NewSession, SessionStop
from tests.fakes import InMemorySessionRepository

T0 = datetime(2026, 12, 22, 8, tzinfo=UTC)
T1 = datetime(2026, 12, 22, 9, tzinfo=UTC)


def test_fake_keeps_the_first_stop_and_returns_it_from_get():
    repo = InMemorySessionRepository()
    transaction_id = asyncio.run(repo.start(NewSession("CP001", 2, "U1", 100, T0)))
    asyncio.run(repo.stop(SessionStop("CP001", transaction_id, 5_100, T1, "Local")))
    asyncio.run(repo.stop(SessionStop("CP001", transaction_id, 9_999, T1, "Other")))  # trụ gửi lại: không đổi
    stored = asyncio.run(repo.get("CP001", transaction_id))
    assert (stored.id_tag, stored.connector_id, stored.energy_wh, stored.stop_reason) == ("U1", 2, 5_000, "Local")
    assert stored.stopped_at == T1


def test_fake_does_not_return_another_charge_points_session():
    repo = InMemorySessionRepository()
    transaction_id = asyncio.run(repo.start(NewSession("CP001", 1, "U1", 0, T0)))
    with pytest.raises(UnknownTransactionError):
        asyncio.run(repo.get("CP002", transaction_id))
