"""Giờ và hàm dựng yêu cầu dùng chung cho các test của ReservationService."""
import asyncio
from datetime import UTC, datetime

from app.modules.reservation.models import NewReservation
from app.modules.reservation.service import ReservationService
from tests.policy import POLICY

NOW = datetime(2026, 12, 22, 8, tzinfo=UTC)
GRACE = POLICY.no_show_grace


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 22, hour, minute, tzinfo=UTC)


def request(start: datetime, end: datetime, user_id=1, charge_point="CP001", connector=1) -> NewReservation:
    return NewReservation(user_id, charge_point, connector, start, end)


class MovableClock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def booked_service(repository, lock, clock):
    """Dịch vụ với hai giữ chỗ 10:00-11:00 (đầu sạc 1 và 2) và một giữ chỗ 14:00-15:00 (đầu sạc 3)."""
    service = ReservationService(repository, lock, POLICY, clock=clock)
    for connector, (start, end) in enumerate([(at(10), at(11)), (at(10), at(11)), (at(14), at(15))], start=1):
        asyncio.run(service.reserve(request(start, end, user_id=connector, connector=connector)))
    return service
