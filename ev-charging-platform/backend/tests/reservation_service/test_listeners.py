import asyncio
import logging

import pytest

from app.modules.reservation.errors import InvalidReservationStateError
from app.modules.reservation.models import Reservation, ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository
from tests.policy import POLICY
from tests.reservation_service.support import NOW, MovableClock, at, request


class Recorder:
    def __init__(self) -> None:
        self.events: list[tuple[str, int]] = []

    async def on_late_cancel(self, reservation: Reservation) -> None:
        self.events.append(("late_cancel", reservation.id))

    async def on_no_show(self, reservation: Reservation) -> None:
        self.events.append(("no_show", reservation.id))


class Broken:
    async def on_late_cancel(self, reservation: Reservation) -> None:
        raise RuntimeError("payment down")

    async def on_no_show(self, reservation: Reservation) -> None:
        raise RuntimeError("payment down")


@pytest.fixture
def clock() -> MovableClock:
    return MovableClock(NOW)


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


def service_with(repository, lock, clock, *listeners) -> ReservationService:
    service = ReservationService(repository, lock, POLICY, clock=clock, listeners=listeners)
    # Giữ chỗ 10:00-11:00; ân hạn 15 phút nên no-show từ 10:15, cửa sổ hủy muộn 30 phút nên hủy muộn từ 09:30.
    asyncio.run(service.reserve(request(at(10), at(11))))
    return service


def cancel(service) -> None:
    asyncio.run(service.cancel(1, 1))


def test_cancelling_well_before_the_window_notifies_nobody(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, recorder)
    cancel(service)  # 08:00, còn 2 giờ
    assert recorder.events == []


def test_cancelling_one_minute_before_the_window_notifies_nobody(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, recorder)
    clock.now = at(9, 29)
    cancel(service)
    assert recorder.events == []


@pytest.mark.parametrize("hour,minute", [(9, 30), (9, 59), (10, 0), (10, 10)])
def test_cancelling_from_the_window_start_on_is_a_late_cancel(repository, lock, clock, recorder, hour, minute):
    service = service_with(repository, lock, clock, recorder)
    clock.now = at(hour, minute)
    cancel(service)
    assert recorder.events == [("late_cancel", 1)]


def test_the_listener_gets_the_reservation_as_cancelled(repository, lock, clock):
    seen: list[ReservationStatus] = []

    class Spy(Recorder):
        async def on_late_cancel(self, reservation):
            seen.append(reservation.status)

    service = service_with(repository, lock, clock, Spy())
    clock.now = at(9, 45)
    cancel(service)
    assert seen == [ReservationStatus.CANCELLED]


def test_nothing_is_announced_when_the_cancel_itself_fails(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, recorder)
    clock.now = at(9, 45)
    repository.force_status(1, ReservationStatus.USED)
    with pytest.raises(InvalidReservationStateError):
        cancel(service)
    assert recorder.events == []


def test_a_no_show_is_announced_once_and_not_again_on_the_next_sweep(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, recorder)
    clock.now = at(10, 15)  # đúng hết ân hạn
    assert asyncio.run(service.expire_no_shows()) == 1
    assert asyncio.run(service.expire_no_shows()) == 0
    assert recorder.events == [("no_show", 1)]


def test_no_show_is_not_announced_before_the_grace_period_ends(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, recorder)
    clock.now = at(10, 14)
    asyncio.run(service.expire_no_shows())
    assert recorder.events == []


def test_a_reservation_that_changed_midway_is_not_announced_as_a_no_show(lock, clock, recorder):
    class CancelledBeforeExpiry(InMemoryReservationRepository):
        async def change_status(self, reservation_id, expected, new):
            if new is ReservationStatus.EXPIRED:
                self.force_status(reservation_id, ReservationStatus.CANCELLED)
            return await super().change_status(reservation_id, expected, new)

    service = service_with(CancelledBeforeExpiry(), lock, clock, recorder)
    clock.now = at(10, 15)
    assert asyncio.run(service.expire_no_shows()) == 0
    assert recorder.events == []


def test_a_failing_listener_does_not_undo_the_cancel_nor_block_the_others(repository, lock, clock, recorder, caplog):
    service = service_with(repository, lock, clock, Broken(), recorder)
    clock.now = at(9, 45)
    with caplog.at_level(logging.ERROR):
        cancelled = asyncio.run(service.cancel(1, 1))
    assert cancelled.status is ReservationStatus.CANCELLED
    assert recorder.events == [("late_cancel", 1)]
    assert any("hủy muộn" in record.getMessage() for record in caplog.records)


def test_a_failing_listener_does_not_stop_the_no_show_sweep(repository, lock, clock, recorder):
    service = service_with(repository, lock, clock, Broken(), recorder)
    clock.now = at(10, 15)
    assert asyncio.run(service.expire_no_shows()) == 1
    assert recorder.events == [("no_show", 1)]
