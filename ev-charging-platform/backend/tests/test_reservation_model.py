import asyncio
import dataclasses
import re
from datetime import datetime, timedelta, UTC

import pytest

from app.db import SCHEMA
from app.modules.reservation.errors import InvalidReservationStateError, ReservationNotFoundError, SlotTakenError
from app.modules.reservation.models import NewReservation, ReservationStatus
from tests.fakes import InMemoryReservationRepository


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 22, hour, minute, tzinfo=UTC)


def booking(user_id: int, start: datetime, end: datetime, charge_point="CP001", connector=1) -> NewReservation:
    return NewReservation(user_id, charge_point, connector, start, end)


@pytest.fixture
def repository() -> InMemoryReservationRepository:
    return InMemoryReservationRepository()


def test_statuses_match_the_check_constraint_in_schema():
    check = re.search(r"status\s+TEXT.*?CHECK \(status IN \((.*?)\)\)", SCHEMA, re.S)
    in_schema = set(re.findall(r"'(\w+)'", check.group(1)))
    assert in_schema == {status.value for status in ReservationStatus}


def test_unknown_status_is_rejected():
    with pytest.raises(ValueError):
        ReservationStatus("bogus")


def test_reservation_is_immutable(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    with pytest.raises(dataclasses.FrozenInstanceError):
        created.status = ReservationStatus.USED


def test_new_reservation_starts_held(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    assert created.status is ReservationStatus.HELD and created.id == 1


@pytest.mark.parametrize("start,end", [
    (at(10, 30), at(11, 30)),  # chồng phần sau
    (at(9, 30), at(10, 30)),   # chồng phần đầu
    (at(10, 15), at(10, 45)),  # nằm trong
    (at(9), at(12)),           # bao trùm
    (at(10), at(11)),          # trùng hẳn
])
def test_overlapping_booking_on_same_connector_is_rejected(repository, start, end):
    asyncio.run(repository.add(booking(1, at(10), at(11))))
    with pytest.raises(SlotTakenError):
        asyncio.run(repository.add(booking(2, start, end)))


@pytest.mark.parametrize("other", [
    booking(2, at(11), at(12)),                    # liền kề phía sau, không chồng
    booking(2, at(9), at(10)),                     # liền kề phía trước, không chồng
    booking(2, at(10), at(11), connector=2),       # đầu sạc khác
    booking(2, at(10), at(11), charge_point="CP002"),  # trụ khác
])
def test_non_conflicting_booking_is_accepted(repository, other):
    asyncio.run(repository.add(booking(1, at(10), at(11))))
    assert asyncio.run(repository.add(other)).status is ReservationStatus.HELD


@pytest.mark.parametrize("released", [ReservationStatus.CANCELLED, ReservationStatus.EXPIRED])
def test_slot_is_free_again_once_reservation_is_cancelled_or_expired(repository, released):
    first = asyncio.run(repository.add(booking(1, at(10), at(11))))
    repository.force_status(first.id, released)
    assert asyncio.run(repository.add(booking(2, at(10), at(11)))).status is ReservationStatus.HELD


def test_slot_stays_blocked_while_its_reservation_is_in_use(repository):
    first = asyncio.run(repository.add(booking(1, at(10), at(11))))
    repository.force_status(first.id, ReservationStatus.USED)  # người đặt đã bắt đầu sạc
    with pytest.raises(SlotTakenError):
        asyncio.run(repository.add(booking(2, at(10, 30), at(11, 30))))
    assert len(repository.reservations) == 1


def test_get_returns_only_the_owners_reservation(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    assert asyncio.run(repository.get(1, created.id)) == created
    with pytest.raises(ReservationNotFoundError):
        asyncio.run(repository.get(2, created.id))
    with pytest.raises(ReservationNotFoundError):
        asyncio.run(repository.get(1, 999))


def test_list_for_user_is_newest_first_and_only_own(repository):
    early = asyncio.run(repository.add(booking(1, at(8), at(9))))
    late = asyncio.run(repository.add(booking(1, at(14), at(15))))
    asyncio.run(repository.add(booking(2, at(10), at(11))))
    assert asyncio.run(repository.list_for_user(1)) == [late, early]


def test_change_status_only_when_current_status_matches(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    held, cancelled, used = ReservationStatus.HELD, ReservationStatus.CANCELLED, ReservationStatus.USED
    assert asyncio.run(repository.change_status(created.id, held, cancelled)).status is cancelled
    with pytest.raises(InvalidReservationStateError):
        asyncio.run(repository.change_status(created.id, held, used))  # không còn held
    assert repository.reservations[created.id].status is cancelled
    with pytest.raises(InvalidReservationStateError):
        asyncio.run(repository.change_status(999, held, used))


GRACE = timedelta(minutes=15)


def test_no_shows_are_held_reservations_past_the_grace_period_after_their_start(repository):
    late = asyncio.run(repository.add(booking(1, at(8), at(9))))
    cancelled = asyncio.run(repository.add(booking(1, at(9), at(10))))
    asyncio.run(repository.add(booking(1, at(12), at(13))))
    repository.force_status(cancelled.id, ReservationStatus.CANCELLED)
    assert asyncio.run(repository.list_no_shows(at(11), GRACE)) == [late]
    assert asyncio.run(repository.list_no_shows(at(7), GRACE)) == []


def test_no_show_boundary_is_exactly_start_plus_grace(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    assert asyncio.run(repository.list_no_shows(at(10, 14), GRACE)) == []  # còn trong ân hạn
    assert asyncio.run(repository.list_no_shows(at(10, 15), GRACE)) == [created]  # đúng lúc hết ân hạn


def test_reservation_that_started_charging_is_never_a_no_show(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    repository.force_status(created.id, ReservationStatus.USED)
    assert asyncio.run(repository.list_no_shows(at(12), GRACE)) == []


def test_zero_grace_makes_a_reservation_a_no_show_the_moment_it_starts(repository):
    created = asyncio.run(repository.add(booking(1, at(10), at(11))))
    assert asyncio.run(repository.list_no_shows(at(10), timedelta(0))) == [created]
