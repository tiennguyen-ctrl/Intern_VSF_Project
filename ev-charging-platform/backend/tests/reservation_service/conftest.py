import pytest

from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY
from tests.reservation_service.support import NOW


@pytest.fixture
def repository() -> InMemoryReservationRepository:
    return InMemoryReservationRepository()


@pytest.fixture
def lock() -> InMemorySlotLock:
    return InMemorySlotLock()


@pytest.fixture
def service(repository, lock) -> ReservationService:
    return ReservationService(repository, lock, POLICY, clock=lambda: NOW)
