from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from app.modules.reservation.errors import InvalidReservationStateError, ReservationNotFoundError, SlotTakenError
from app.modules.reservation.models import NewReservation, Reservation, ReservationStatus


ACTIVE_STATUSES = (ReservationStatus.HELD, ReservationStatus.USED)


class InMemoryReservationRepository:
    def __init__(self) -> None:
        self.reservations: dict[int, Reservation] = {}

    async def add(self, reservation: NewReservation) -> Reservation:
        if any(self._overlaps_active(existing, reservation) for existing in self.reservations.values()):
            raise SlotTakenError(reservation.connector_id)
        created = Reservation(
            len(self.reservations) + 1, reservation.user_id, reservation.charge_point_id,
            reservation.connector_id, reservation.starts_at, reservation.ends_at, ReservationStatus.HELD,
        )
        self.reservations[created.id] = created
        return created

    async def get(self, user_id: int, reservation_id: int) -> Reservation:
        reservation = self.reservations.get(reservation_id)
        if reservation is None or reservation.user_id != user_id:
            raise ReservationNotFoundError(reservation_id)
        return reservation

    async def list_for_user(self, user_id: int) -> list[Reservation]:
        mine = [r for r in self.reservations.values() if r.user_id == user_id]
        return sorted(mine, key=lambda r: r.starts_at, reverse=True)

    async def change_status(
        self, reservation_id: int, expected: ReservationStatus, new: ReservationStatus
    ) -> Reservation:
        reservation = self.reservations.get(reservation_id)
        if reservation is None or reservation.status is not expected:
            raise InvalidReservationStateError(reservation_id)
        return self.force_status(reservation_id, new)

    def force_status(self, reservation_id: int, status: ReservationStatus) -> Reservation:
        """Chỉ dùng trong test để dựng sẵn trạng thái, bỏ qua kiểm tra chuyển trạng thái."""
        reservation = self.reservations[reservation_id]
        updated = Reservation(
            reservation.id, reservation.user_id, reservation.charge_point_id, reservation.connector_id,
            reservation.starts_at, reservation.ends_at, status,
        )
        self.reservations[reservation_id] = updated
        return updated

    async def list_no_shows(self, now: datetime, grace: timedelta) -> list[Reservation]:
        held = (r for r in self.reservations.values() if r.status is ReservationStatus.HELD)
        late = [r for r in held if r.starts_at + grace <= now]
        return sorted(late, key=lambda r: r.starts_at)

    async def list_current(
        self, charge_point_id: str, connector_id: int, now: datetime, lead: timedelta
    ) -> list[Reservation]:
        current = [
            r for r in self.reservations.values()
            if (r.charge_point_id, r.connector_id) == (charge_point_id, connector_id)
            and r.status in ACTIVE_STATUSES and r.starts_at - lead <= now < r.ends_at
        ]
        return sorted(current, key=lambda r: r.starts_at)

    @staticmethod
    def _overlaps_active(existing: Reservation, new: NewReservation) -> bool:
        """Giống ràng buộc EXCLUDE trong cơ sở dữ liệu: khoảng [bắt đầu, kết thúc) chồng nhau trên cùng đầu sạc,
        chỉ tính giữ chỗ còn hiệu lực (đang giữ hoặc đang sạc)."""
        same_connector = (existing.charge_point_id, existing.connector_id) == (new.charge_point_id, new.connector_id)
        return (
            existing.status in ACTIVE_STATUSES
            and same_connector
            and existing.starts_at < new.ends_at
            and new.starts_at < existing.ends_at
        )


class InMemorySlotLock:
    """Khóa đầu sạc giả, cùng cách ứng xử với bản Redis nhưng không có thời hạn tự hết."""

    def __init__(self) -> None:
        self.held: set[tuple[str, int]] = set()
        self.acquired: list[tuple[str, int]] = []

    @asynccontextmanager
    async def hold(self, charge_point_id: str, connector_id: int) -> AsyncGenerator[None, None]:
        key = (charge_point_id, connector_id)
        if key in self.held:
            raise SlotTakenError(connector_id)
        self.held.add(key)
        self.acquired.append(key)
        try:
            yield
        finally:
            self.held.discard(key)
