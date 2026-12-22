"""Giữ chỗ: tạo, khung giờ, khóa theo khung giờ, giới hạn số giữ chỗ."""
import asyncio
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from app.modules.reservation.errors import (
    InvalidTimeWindowError,
    SlotTakenError,
    TimeWindowProblem,
    TooManyReservationsError,
)
from app.modules.reservation.models import ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository
from tests.policy import POLICY
from tests.reservation_service.support import NOW, at, request


class SlowRepository(InMemoryReservationRepository):
    """Ghi chậm một nhịp, để các yêu cầu khác kịp đến trong lúc khóa còn được giữ."""

    def __init__(self) -> None:
        super().__init__()
        self.add_calls = 0

    async def add(self, reservation):
        self.add_calls += 1
        await asyncio.sleep(0.01)
        return await super().add(reservation)


class FailingRepository(InMemoryReservationRepository):
    async def add(self, reservation):
        raise RuntimeError("database down")


def test_reserve_creates_a_held_reservation_and_releases_the_lock(service, lock):
    created = asyncio.run(service.reserve(request(at(10), at(11))))
    assert created.status is ReservationStatus.HELD
    assert (created.user_id, created.charge_point_id, created.connector_id) == (1, "CP001", 1)
    assert lock.acquired == [("CP001", 1)] and lock.held == set()


@pytest.mark.parametrize("start,end,problem", [
    (at(7), at(9), TimeWindowProblem.IN_THE_PAST),
    (at(12), at(11), TimeWindowProblem.END_NOT_AFTER_START),
    (at(12), at(12), TimeWindowProblem.END_NOT_AFTER_START),  # độ dài bằng 0
    (at(12), at(12) + POLICY.max_duration + timedelta(minutes=1), TimeWindowProblem.TOO_LONG),
    (datetime(2026, 12, 22, 12), datetime(2026, 12, 22, 13), TimeWindowProblem.NO_TIMEZONE),
    (NOW + POLICY.max_advance + timedelta(minutes=1), NOW + POLICY.max_advance + timedelta(hours=1),
     TimeWindowProblem.TOO_FAR_AHEAD),
])
def test_invalid_time_window_is_rejected_with_its_reason_before_taking_the_lock(
    service, repository, lock, start, end, problem
):
    with pytest.raises(InvalidTimeWindowError) as raised:
        asyncio.run(service.reserve(request(start, end)))
    assert raised.value.problem is problem
    assert lock.acquired == [] and repository.reservations == {}


def test_boundaries_are_accepted(service):
    assert asyncio.run(service.reserve(request(NOW, NOW + timedelta(minutes=30)))).id == 1  # bắt đầu đúng lúc này
    assert asyncio.run(service.reserve(request(at(12), at(12) + POLICY.max_duration))).id == 2  # đúng mức tối đa


def test_overlapping_reservation_is_rejected_and_lock_is_released(service, repository, lock):
    asyncio.run(service.reserve(request(at(10), at(11))))
    with pytest.raises(SlotTakenError):
        asyncio.run(service.reserve(request(at(10, 30), at(11, 30), user_id=2)))
    assert len(repository.reservations) == 1 and lock.held == set()


def test_reservation_is_rejected_without_touching_the_repository_when_lock_is_held(service, repository, lock):
    lock.held.add(("CP001", 1))
    with pytest.raises(SlotTakenError):
        asyncio.run(service.reserve(request(at(10), at(11))))
    assert repository.reservations == {}


def test_lock_is_released_when_the_repository_fails(lock):
    service = ReservationService(FailingRepository(), lock, POLICY, clock=lambda: NOW)
    with pytest.raises(RuntimeError):
        asyncio.run(service.reserve(request(at(10), at(11))))
    assert lock.held == set()


def test_different_connectors_do_not_block_each_other(service, lock):
    asyncio.run(service.reserve(request(at(10), at(11), connector=1)))
    asyncio.run(service.reserve(request(at(10), at(11), connector=2)))
    assert lock.acquired == [("CP001", 1), ("CP001", 2)]


def test_concurrent_requests_for_one_slot_let_exactly_one_through_the_lock(lock):
    repository = SlowRepository()
    service = ReservationService(repository, lock, POLICY, clock=lambda: NOW)

    async def book_ten_users():
        attempts = [service.reserve(request(at(10), at(11), user_id=user)) for user in range(1, 11)]
        return await asyncio.gather(*attempts, return_exceptions=True)

    results = asyncio.run(book_ten_users())
    assert sum(not isinstance(r, Exception) for r in results) == 1
    assert sum(isinstance(r, SlotTakenError) for r in results) == 9
    assert repository.add_calls == 1  # 9 yêu cầu còn lại bị chặn ở khóa, không chạm tới kho dữ liệu
    assert lock.held == set()


def test_booking_exactly_at_the_advance_limit_is_accepted(service):
    start = NOW + POLICY.max_advance
    assert asyncio.run(service.reserve(request(start, start + timedelta(hours=1)))).status is ReservationStatus.HELD


def _fill_active_limit(service, user_id=1):
    for connector in range(1, POLICY.max_active + 1):
        asyncio.run(service.reserve(request(at(10), at(11), user_id=user_id, connector=connector)))


def test_user_cannot_hold_more_than_the_active_limit(service, repository):
    _fill_active_limit(service)
    with pytest.raises(TooManyReservationsError):
        asyncio.run(service.reserve(request(at(10), at(11), connector=POLICY.max_active + 1)))
    assert len(repository.reservations) == POLICY.max_active


def test_limit_is_per_user(service):
    _fill_active_limit(service)
    created = asyncio.run(service.reserve(request(at(10), at(11), user_id=2, connector=9)))
    assert created.status is ReservationStatus.HELD


def test_cancelled_and_ended_reservations_do_not_count_toward_the_limit(service, repository):
    _fill_active_limit(service)
    asyncio.run(service.cancel(1, 1))  # một cái hủy
    asyncio.run(service.reserve(request(at(10), at(11), connector=7)))  # đặt lại được
    repository.reservations[2] = replace(repository.reservations[2], ends_at=NOW)  # một cái đã qua giờ kết thúc
    asyncio.run(service.reserve(request(at(10), at(11), connector=8)))


def test_limit_is_checked_before_taking_the_lock(service, lock):
    _fill_active_limit(service)
    lock.acquired.clear()
    with pytest.raises(TooManyReservationsError):
        asyncio.run(service.reserve(request(at(10), at(11), connector=9)))
    assert lock.acquired == []
