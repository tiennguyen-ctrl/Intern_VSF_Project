import asyncio
import logging
from datetime import UTC, datetime

import pytest

from app.modules.session.errors import UnknownTransactionError
from app.modules.session.models import ChargingSession, NewSession, SessionStop
from app.modules.session.service import SessionService
from tests.fakes import InMemorySessionRepository

T0 = datetime(2026, 12, 22, 8, tzinfo=UTC)
T1 = datetime(2026, 12, 22, 9, tzinfo=UTC)


class Recorder:
    def __init__(self) -> None:
        self.stopped: list[ChargingSession] = []

    async def on_session_stopped(self, session: ChargingSession) -> None:
        self.stopped.append(session)


class Broken:
    async def on_session_stopped(self, session: ChargingSession) -> None:
        raise RuntimeError("payment down")


def started(*listeners) -> tuple[SessionService, int]:
    service = SessionService(InMemorySessionRepository(), listeners=listeners)
    return service, asyncio.run(service.start(NewSession("CP001", 1, "U1", 100, T0)))


def stop(service, transaction_id, meter_stop=5_100, charge_point="CP001") -> None:
    asyncio.run(service.stop(SessionStop(charge_point, transaction_id, meter_stop, T1, "Local")))


def test_starting_a_session_announces_nothing():
    recorder = Recorder()
    started(recorder)
    assert recorder.stopped == []


def test_stopping_announces_the_stored_session_with_its_energy():
    recorder = Recorder()
    service, transaction_id = started(recorder)
    stop(service, transaction_id)
    (session,) = recorder.stopped
    assert (session.transaction_id, session.id_tag, session.energy_wh, session.stopped_at) == (
        transaction_id, "U1", 5_000, T1)


def test_a_repeated_stop_is_announced_again_but_with_the_first_stop_readings():
    recorder = Recorder()
    service, transaction_id = started(recorder)
    stop(service, transaction_id, meter_stop=5_100)
    stop(service, transaction_id, meter_stop=9_999)
    assert [s.energy_wh for s in recorder.stopped] == [5_000, 5_000]


def test_stopping_an_unknown_session_fails_and_announces_nothing():
    recorder = Recorder()
    service, transaction_id = started(recorder)
    with pytest.raises(UnknownTransactionError):
        stop(service, transaction_id + 1)
    with pytest.raises(UnknownTransactionError):
        stop(service, transaction_id, charge_point="CP002")
    assert recorder.stopped == []


def test_a_failing_listener_neither_breaks_the_stop_nor_blocks_the_others(caplog):
    recorder = Recorder()
    service, transaction_id = started(Broken(), recorder)
    with caplog.at_level(logging.ERROR):
        stop(service, transaction_id)
    assert len(recorder.stopped) == 1
    assert any(f"phiên sạc {transaction_id} dừng" in record.getMessage() for record in caplog.records)


def test_without_listeners_stopping_just_works():
    service, transaction_id = started()
    stop(service, transaction_id)
