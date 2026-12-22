import asyncio

import pytest

from app.modules.reservation.errors import UnpaidPenaltyError
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY
from tests.reservation_service.support import NOW, at, request


class Debts:
    def __init__(self, *debtors: int) -> None:
        self.debtors = set(debtors)
        self.asked: list[int] = []

    async def has_unpaid_penalty(self, user_id: int) -> bool:
        self.asked.append(user_id)
        return user_id in self.debtors


def service_for(debts, repository=None, lock=None) -> ReservationService:
    return ReservationService(
        repository or InMemoryReservationRepository(), lock or InMemorySlotLock(), POLICY,
        clock=lambda: NOW, debts=debts,
    )


def test_someone_with_an_unpaid_penalty_cannot_reserve_and_nothing_is_stored():
    repository, lock = InMemoryReservationRepository(), InMemorySlotLock()
    service = service_for(Debts(1), repository, lock)
    with pytest.raises(UnpaidPenaltyError):
        asyncio.run(service.reserve(request(at(10), at(11), user_id=1)))
    assert repository.reservations == {} and lock.acquired == []


def test_the_debt_of_one_user_does_not_block_another():
    service = service_for(Debts(1))
    assert asyncio.run(service.reserve(request(at(10), at(11), user_id=2))).user_id == 2


def test_after_paying_the_user_can_reserve_again():
    debts = Debts(1)
    service = service_for(debts)
    with pytest.raises(UnpaidPenaltyError):
        asyncio.run(service.reserve(request(at(10), at(11))))
    debts.debtors.clear()
    assert asyncio.run(service.reserve(request(at(10), at(11)))).user_id == 1


def test_a_bad_time_window_is_reported_before_the_debt_is_even_checked():
    debts = Debts(1)
    service = service_for(debts)
    with pytest.raises(Exception) as raised:
        asyncio.run(service.reserve(request(at(7), at(9))))  # đã qua giờ bắt đầu
    assert not isinstance(raised.value, UnpaidPenaltyError) and debts.asked == []


def test_the_debt_is_reported_even_when_the_active_limit_is_also_reached():
    debts = Debts()
    service = service_for(debts)
    for connector in range(1, POLICY.max_active + 1):
        asyncio.run(service.reserve(request(at(10), at(11), connector=connector)))
    debts.debtors.add(1)  # giờ mới nợ: người dùng vừa đầy hạn mức vừa còn nợ
    with pytest.raises(UnpaidPenaltyError):
        asyncio.run(service.reserve(request(at(12), at(13), connector=9)))


def test_without_a_debt_source_nobody_is_blocked():
    service = ReservationService(InMemoryReservationRepository(), InMemorySlotLock(), POLICY, clock=lambda: NOW)
    assert asyncio.run(service.reserve(request(at(10), at(11)))).user_id == 1
