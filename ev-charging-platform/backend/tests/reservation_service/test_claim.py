"""Bắt đầu sạc: chủ giữ chỗ nhận quyền, người khác bị chặn."""
import asyncio

import pytest

from app.modules.reservation.errors import (
    ConnectorReservedError,
    InvalidReservationStateError,
)
from app.modules.reservation.models import ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository
from tests.policy import POLICY
from tests.reservation_service.support import NOW, at, request, MovableClock, booked_service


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
