"""Hủy và liệt kê giữ chỗ của tôi."""
import asyncio

import pytest

from app.modules.reservation.errors import (
    InvalidReservationStateError,
    ReservationNotFoundError,
)
from app.modules.reservation.models import ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository
from tests.policy import POLICY
from tests.reservation_service.support import NOW, at, request


class StatusChangesAfterRead(InMemoryReservationRepository):
    """Giữ chỗ được dùng ngay sau khi service đọc thấy 'held', trước khi service kịp hủy."""

    async def get(self, user_id, reservation_id):
        reservation = await super().get(user_id, reservation_id)
        self.force_status(reservation_id, ReservationStatus.USED)
        return reservation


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
