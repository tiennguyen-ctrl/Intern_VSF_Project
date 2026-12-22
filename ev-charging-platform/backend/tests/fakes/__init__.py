"""Các bản giả (in-memory) dùng thay kho dữ liệu và khóa thật trong test, chia theo module."""
from tests.fakes.account import InMemoryAccountRepository
from tests.fakes.device import InMemoryChargePointRepository
from tests.fakes.ledger import InMemoryLedgerRepository
from tests.fakes.payment import InMemoryPaymentOrderRepository
from tests.fakes.reservation import InMemoryReservationRepository, InMemorySlotLock
from tests.fakes.session import InMemorySessionRepository
from tests.fakes.station import InMemoryStationRepository
from tests.fakes.vehicle import InMemoryVehicleRepository

__all__ = [
    "InMemoryAccountRepository",
    "InMemoryChargePointRepository",
    "InMemoryLedgerRepository",
    "InMemoryPaymentOrderRepository",
    "InMemoryReservationRepository",
    "InMemorySessionRepository",
    "InMemorySlotLock",
    "InMemoryStationRepository",
    "InMemoryVehicleRepository",
]
