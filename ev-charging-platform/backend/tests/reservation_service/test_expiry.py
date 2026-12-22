"""Tự hết hạn khi không đến."""
import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest

from app.modules.reservation.errors import (
    SlotTakenError,
)
from app.modules.reservation.models import ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY
from tests.reservation_service.support import NOW, at, request, MovableClock, booked_service


class StatusChangesBeforeExpiry(InMemoryReservationRepository):
    """Giữ chỗ đầu tiên vừa bị hủy ngay trước khi tác vụ kịp chuyển nó sang 'expired'."""

    async def change_status(self, reservation_id, expected, new):
        if new is ReservationStatus.EXPIRED and reservation_id == 1:
            self.force_status(1, ReservationStatus.CANCELLED)
        return await super().change_status(reservation_id, expected, new)


def test_expire_no_shows_expires_only_reservations_past_the_grace_period(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 15)
    assert asyncio.run(service.expire_no_shows()) == 2
    assert [r.status for r in repository.reservations.values()] == [
        ReservationStatus.EXPIRED, ReservationStatus.EXPIRED, ReservationStatus.HELD,
    ]


def test_expire_no_shows_waits_for_the_end_of_the_grace_period(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 14)
    assert asyncio.run(service.expire_no_shows()) == 0
    assert {r.status for r in repository.reservations.values()} == {ReservationStatus.HELD}


def test_expire_no_shows_leaves_cancelled_and_used_reservations_alone(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    asyncio.run(service.cancel(1, 1))
    repository.force_status(2, ReservationStatus.USED)
    clock.now = at(12)
    assert asyncio.run(service.expire_no_shows()) == 0
    assert [r.status for r in repository.reservations.values()][:2] == [
        ReservationStatus.CANCELLED, ReservationStatus.USED,
    ]


def test_expire_no_shows_is_idempotent(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(12)
    assert asyncio.run(service.expire_no_shows()) == 2
    assert asyncio.run(service.expire_no_shows()) == 0


def test_expire_no_shows_skips_a_reservation_changed_midway_and_still_handles_the_rest():
    repository, clock = StatusChangesBeforeExpiry(), MovableClock(NOW)
    service = booked_service(repository, InMemorySlotLock(), clock)
    clock.now = at(12)
    assert asyncio.run(service.expire_no_shows()) == 1
    assert repository.reservations[1].status is ReservationStatus.CANCELLED  # không bị ghi đè
    assert repository.reservations[2].status is ReservationStatus.EXPIRED


def test_slot_of_a_no_show_can_be_booked_again_for_the_remaining_time(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 20)
    with pytest.raises(SlotTakenError):
        asyncio.run(service.reserve(request(at(10, 30), at(11), user_id=9, connector=1)))
    asyncio.run(service.expire_no_shows())
    assert asyncio.run(service.reserve(request(at(10, 30), at(11), user_id=9, connector=1))).status \
        is ReservationStatus.HELD


def test_a_longer_grace_period_delays_expiry(repository, lock):
    clock = MovableClock(NOW)
    service = ReservationService(repository, lock, replace(POLICY, no_show_grace=timedelta(minutes=30)), clock=clock)
    asyncio.run(service.reserve(request(at(10), at(11))))
    clock.now = at(10, 29)
    assert asyncio.run(service.expire_no_shows()) == 0
    clock.now = at(10, 30)
    assert asyncio.run(service.expire_no_shows()) == 1
