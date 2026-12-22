import asyncio
import pytest

from app.modules.ledger.models import TransferKind
from app.modules.payment.models import OrderStatus
from app.modules.payment.penalty import PenaltyCharger, PenaltyPolicy
from app.modules.reservation.models import Reservation, ReservationStatus
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY
from tests.reservation_service.support import NOW, MovableClock, at, request

FEES = PenaltyPolicy(late_cancel_fee=10_000, no_show_fee=20_000)


@pytest.fixture
def clock() -> MovableClock:
    return MovableClock(NOW)


@pytest.fixture
def reservations(payments, clock) -> ReservationService:
    """Giữ chỗ nối với thanh toán thật (bản giả trong bộ nhớ): người đặt 1, 10:00-11:00."""
    service = ReservationService(
        InMemoryReservationRepository(), InMemorySlotLock(), POLICY, clock=clock,
        listeners=[PenaltyCharger(payments, FEES)],
    )
    asyncio.run(service.reserve(request(at(10), at(11), user_id=1)))
    return service


def orders_of(payments, user_id=1):
    return asyncio.run(payments.list_mine(user_id))


def test_a_late_cancel_creates_one_pending_penalty_of_the_late_cancel_fee(reservations, payments, clock):
    clock.now = at(9, 45)
    asyncio.run(reservations.cancel(1, 1))
    (order,) = orders_of(payments)
    assert (order.kind, order.amount, order.status) == (TransferKind.PENALTY, 10_000, OrderStatus.PENDING)
    assert order.source_key == "reservation:1" and order.user_id == 1


def test_a_no_show_creates_a_penalty_of_the_no_show_fee(reservations, payments, clock):
    clock.now = at(10, 15)
    asyncio.run(reservations.expire_no_shows())
    (order,) = orders_of(payments)
    assert (order.kind, order.amount, order.source_key) == (TransferKind.PENALTY, 20_000, "reservation:1")


def test_an_early_cancel_costs_nothing(reservations, payments):
    asyncio.run(reservations.cancel(1, 1))
    assert orders_of(payments) == []


def test_the_penalty_goes_to_the_one_who_booked_not_to_someone_else(reservations, payments, clock):
    clock.now = at(9, 45)
    asyncio.run(reservations.cancel(1, 1))
    assert orders_of(payments, user_id=2) == []


def test_the_same_event_arriving_twice_does_not_charge_twice(payments):
    charger = PenaltyCharger(payments, FEES)
    held = Reservation(1, 1, "CP001", 1, at(10), at(11), ReservationStatus.CANCELLED)
    asyncio.run(charger.on_late_cancel(held))
    asyncio.run(charger.on_late_cancel(held))
    assert len(orders_of(payments)) == 1
