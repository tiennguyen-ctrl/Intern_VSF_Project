import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, UTC

import pytest

from app.modules.reservation.errors import (
    ConnectorReservedError,
    InvalidReservationStateError,
    InvalidTimeWindowError,
    ReservationNotFoundError,
    SlotTakenError,
    TimeWindowProblem,
    TooManyReservationsError,
)
from app.modules.reservation.models import NewReservation, ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY

NOW = datetime(2026, 12, 22, 8, tzinfo=UTC)
GRACE = POLICY.no_show_grace


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 22, hour, minute, tzinfo=UTC)


def request(start: datetime, end: datetime, user_id=1, charge_point="CP001", connector=1) -> NewReservation:
    return NewReservation(user_id, charge_point, connector, start, end)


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


class StatusChangesAfterRead(InMemoryReservationRepository):
    """Giữ chỗ được dùng ngay sau khi service đọc thấy 'held', trước khi service kịp hủy."""

    async def get(self, user_id, reservation_id):
        reservation = await super().get(user_id, reservation_id)
        self.force_status(reservation_id, ReservationStatus.USED)
        return reservation


@pytest.fixture
def repository() -> InMemoryReservationRepository:
    return InMemoryReservationRepository()


@pytest.fixture
def lock() -> InMemorySlotLock:
    return InMemorySlotLock()


@pytest.fixture
def service(repository, lock) -> ReservationService:
    return ReservationService(repository, lock, POLICY, clock=lambda: NOW)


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


def test_cancel_marks_the_reservation_cancelled(service, repository):
    created = asyncio.run(service.reserve(request(at(10), at(11))))
    cancelled = asyncio.run(service.cancel(1, created.id))
    assert cancelled.status is ReservationStatus.CANCELLED
    assert repository.reservations[created.id].status is ReservationStatus.CANCELLED


def test_slot_can_be_reserved_again_after_cancel(service):
    created = asyncio.run(service.reserve(request(at(10), at(11))))
    asyncio.run(service.cancel(1, created.id))
    again = asyncio.run(service.reserve(request(at(10), at(11), user_id=2)))
    assert again.status is ReservationStatus.HELD


def test_cancel_unknown_reservation_is_not_found(service):
    with pytest.raises(ReservationNotFoundError):
        asyncio.run(service.cancel(1, 999))


def test_cancel_someone_elses_reservation_is_not_found_and_leaves_it_held(service, repository):
    created = asyncio.run(service.reserve(request(at(10), at(11), user_id=1)))
    with pytest.raises(ReservationNotFoundError):
        asyncio.run(service.cancel(2, created.id))
    assert repository.reservations[created.id].status is ReservationStatus.HELD


@pytest.mark.parametrize("status", [ReservationStatus.CANCELLED, ReservationStatus.USED, ReservationStatus.EXPIRED])
def test_cancel_is_rejected_unless_reservation_is_held(service, repository, status):
    created = asyncio.run(service.reserve(request(at(10), at(11))))
    repository.force_status(created.id, status)
    with pytest.raises(InvalidReservationStateError):
        asyncio.run(service.cancel(1, created.id))
    assert repository.reservations[created.id].status is status


def test_list_mine_returns_only_my_reservations_newest_first(service):
    early = asyncio.run(service.reserve(request(at(9), at(10), user_id=1)))
    late = asyncio.run(service.reserve(request(at(12), at(13), user_id=1)))
    asyncio.run(service.reserve(request(at(15), at(16), user_id=2)))
    assert [r.id for r in asyncio.run(service.list_mine(1))] == [late.id, early.id]


def test_list_mine_is_empty_for_a_user_without_reservations(service):
    assert asyncio.run(service.list_mine(7)) == []


def test_cancel_does_not_overwrite_a_status_changed_after_it_was_read(lock):
    repository = StatusChangesAfterRead()
    service = ReservationService(repository, lock, POLICY, clock=lambda: NOW)
    created = asyncio.run(service.reserve(request(at(10), at(11))))
    with pytest.raises(InvalidReservationStateError):
        asyncio.run(service.cancel(1, created.id))
    assert repository.reservations[created.id].status is ReservationStatus.USED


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


class MovableClock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class StatusChangesBeforeExpiry(InMemoryReservationRepository):
    """Giữ chỗ đầu tiên vừa bị hủy ngay trước khi tác vụ kịp chuyển nó sang 'expired'."""

    async def change_status(self, reservation_id, expected, new):
        if new is ReservationStatus.EXPIRED and reservation_id == 1:
            self.force_status(1, ReservationStatus.CANCELLED)
        return await super().change_status(reservation_id, expected, new)


def booked_service(repository, lock, clock):
    """Dịch vụ với hai giữ chỗ 10:00-11:00 (đầu sạc 1 và 2) và một giữ chỗ 14:00-15:00 (đầu sạc 3)."""
    service = ReservationService(repository, lock, POLICY, clock=clock)
    for connector, (start, end) in enumerate([(at(10), at(11)), (at(10), at(11)), (at(14), at(15))], start=1):
        asyncio.run(service.reserve(request(start, end, user_id=connector, connector=connector)))
    return service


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


HELD, USED = ReservationStatus.HELD, ReservationStatus.USED


def claim(service, user_id=1, connector=1):
    asyncio.run(service.claim_connector(user_id, "CP001", connector))


def status_of(repository, reservation_id=1):
    return repository.reservations[reservation_id].status


def test_holder_starting_charging_turns_the_reservation_into_used(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10)
    claim(service)
    assert status_of(repository) is USED


def test_holder_may_arrive_early_within_the_grace_period_but_not_earlier(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(9, 44)  # sớm hơn ân hạn: chưa tính là đang giữ chỗ, xử lý như khách
    claim(service)
    assert status_of(repository) is HELD
    clock.now = at(9, 45)  # đúng 15 phút trước giờ bắt đầu
    claim(service)
    assert status_of(repository) is USED


def test_someone_else_cannot_start_charging_on_a_held_connector(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 5)
    with pytest.raises(ConnectorReservedError):
        claim(service, user_id=2)  # người dùng 2 chỉ có giữ chỗ ở đầu sạc 2
    assert status_of(repository) is HELD


def test_connector_without_reservation_is_open(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 5)
    claim(service, user_id=7, connector=4)  # không có giữ chỗ nào trên đầu sạc 4: không lỗi
    assert [r.status for r in repository.reservations.values()] == [HELD, HELD, HELD]


def test_holder_already_charging_is_let_through_without_changes(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10)
    claim(service)
    claim(service)  # bắt đầu lại phiên sạc khác trong cùng khung giờ
    assert status_of(repository) is USED


def test_connector_in_use_stays_closed_to_other_users(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10)
    claim(service)
    with pytest.raises(ConnectorReservedError):
        claim(service, user_id=2)


@pytest.mark.parametrize("released", [ReservationStatus.CANCELLED, ReservationStatus.EXPIRED])
def test_cancelled_and_expired_reservations_do_not_block_the_connector(repository, lock, released):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    repository.force_status(1, released)
    clock.now = at(10, 5)
    claim(service, user_id=2, connector=1)
    asyncio.run(service.ensure_open_to_guests("CP001", 1))


def test_reservation_that_ended_no_longer_blocks_the_connector(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(11)  # đúng giờ kết thúc
    claim(service, user_id=2, connector=1)
    asyncio.run(service.ensure_open_to_guests("CP001", 1))
    assert status_of(repository) is HELD  # không bị đổi, để tác vụ no-show xử lý


def test_guest_is_blocked_only_while_the_reservation_is_current(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    guest = lambda: asyncio.run(service.ensure_open_to_guests("CP001", 1))  # noqa: E731
    clock.now = at(9, 44)
    guest()
    clock.now = at(9, 45)
    with pytest.raises(ConnectorReservedError):
        guest()
    clock.now = at(10, 59)
    with pytest.raises(ConnectorReservedError):
        guest()
    clock.now = at(11)
    guest()


def test_connector_without_any_reservation_is_open_to_guests(repository, lock):
    clock = MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10, 5)
    asyncio.run(service.ensure_open_to_guests("CP001", 4))


def test_next_holder_arriving_early_is_not_blocked_by_the_one_still_charging(repository, lock):
    clock = MovableClock(NOW)
    service = ReservationService(repository, lock, POLICY, clock=clock)
    asyncio.run(service.reserve(request(at(10), at(11), user_id=1)))
    asyncio.run(service.reserve(request(at(11), at(12), user_id=2)))
    clock.now = at(10)
    claim(service, user_id=1)
    clock.now = at(10, 50)  # giữ chỗ của người dùng 2 đã vào dung sai đến sớm
    claim(service, user_id=2)
    assert [r.status for r in repository.reservations.values()] == [USED, USED]
    with pytest.raises(ConnectorReservedError):
        claim(service, user_id=3)


class CancelledAfterListing(InMemoryReservationRepository):
    """Giữ chỗ bị hủy ngay sau khi service đã thấy nó còn hiệu lực, trước khi kịp chuyển sang 'used'."""

    async def list_current(self, *args):
        found = await super().list_current(*args)
        for reservation in found:
            self.force_status(reservation.id, ReservationStatus.CANCELLED)
        return found


def test_claim_does_not_overwrite_a_reservation_cancelled_in_the_meantime(lock):
    repository, clock = CancelledAfterListing(), MovableClock(NOW)
    service = booked_service(repository, lock, clock)
    clock.now = at(10)
    with pytest.raises(InvalidReservationStateError):
        claim(service)
    assert status_of(repository) is ReservationStatus.CANCELLED

