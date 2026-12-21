from datetime import datetime, timedelta
from typing import Protocol

import asyncpg

from app.modules.device.errors import ChargePointNotFoundError
from app.modules.reservation.errors import InvalidReservationStateError, ReservationNotFoundError, SlotTakenError
from app.modules.reservation.models import NewReservation, Reservation, ReservationStatus


class ReservationRepository(Protocol):
    async def add(self, reservation: NewReservation) -> Reservation: ...
    async def get(self, user_id: int, reservation_id: int) -> Reservation: ...
    async def list_for_user(self, user_id: int) -> list[Reservation]: ...
    async def change_status(
        self, reservation_id: int, expected: ReservationStatus, new: ReservationStatus
    ) -> Reservation: ...
    async def list_no_shows(self, now: datetime, grace: timedelta) -> list[Reservation]: ...
    async def list_current(
        self, charge_point_id: str, connector_id: int, now: datetime, lead: timedelta
    ) -> list[Reservation]: ...


def _reservation(row: asyncpg.Record) -> Reservation:
    return Reservation(
        row["id"], row["user_id"], row["charge_point_id"], row["connector_id"],
        row["starts_at"], row["ends_at"], ReservationStatus(row["status"]),
    )


class PostgresReservationRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    # Thêm giữ chỗ mới (trạng thái ban đầu 'held').
    # Chồng giờ với giữ chỗ đang giữ hoặc đang sạc -> SlotTakenError; đầu sạc không có -> ChargePointNotFoundError.
    async def add(self, reservation: NewReservation) -> Reservation:
        try:
            row = await self._pool.fetchrow(
                "INSERT INTO reservations (user_id, charge_point_id, connector_id, starts_at, ends_at) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING *",
                reservation.user_id, reservation.charge_point_id, reservation.connector_id,
                reservation.starts_at, reservation.ends_at,
            )
        except asyncpg.ExclusionViolationError as error:
            raise SlotTakenError(reservation.connector_id) from error
        except asyncpg.ForeignKeyViolationError as error:
            raise ChargePointNotFoundError(reservation.charge_point_id) from error
        return _reservation(row)

    # Lấy một giữ chỗ theo id và người đặt.
    # Của người khác hoặc không có đều -> ReservationNotFoundError (không lộ dữ liệu người khác).
    async def get(self, user_id: int, reservation_id: int) -> Reservation:
        row = await self._pool.fetchrow(
            "SELECT * FROM reservations WHERE id = $1 AND user_id = $2", reservation_id, user_id
        )
        if row is None:
            raise ReservationNotFoundError(reservation_id)
        return _reservation(row)

    # Danh sách giữ chỗ của một người, mới nhất trước.
    async def list_for_user(self, user_id: int) -> list[Reservation]:
        rows = await self._pool.fetch(
            "SELECT * FROM reservations WHERE user_id = $1 ORDER BY starts_at DESC", user_id
        )
        return [_reservation(row) for row in rows]

    # Đổi trạng thái chỉ khi đang đúng trạng thái `expected`, kiểm tra và ghi trong một câu lệnh (nguyên tử).
    # Nhờ vậy hai việc chạy song song (hủy, hết hạn, bắt đầu sạc) không ghi đè nhau;
    # người đến sau thấy trạng thái đã đổi -> InvalidReservationStateError.
    async def change_status(
        self, reservation_id: int, expected: ReservationStatus, new: ReservationStatus
    ) -> Reservation:
        row = await self._pool.fetchrow(
            "UPDATE reservations SET status = $3 WHERE id = $1 AND status = $2 RETURNING *",
            reservation_id, expected.value, new.value,
        )
        if row is None:
            raise InvalidReservationStateError(reservation_id)
        return _reservation(row)

    # Các giữ chỗ đang hiệu lực trên một đầu sạc tại thời điểm `now`: còn 'held' hoặc đang sạc ('used'),
    # chưa hết giờ, và đã đến giờ bắt đầu (cho phép đến sớm `lead`). Thường 0 hoặc 1, có thể 2 khi hai giữ chỗ liền kề.
    async def list_current(
        self, charge_point_id: str, connector_id: int, now: datetime, lead: timedelta
    ) -> list[Reservation]:
        rows = await self._pool.fetch(
            "SELECT * FROM reservations WHERE charge_point_id = $1 AND connector_id = $2 "
            "AND status IN ($3, $4) AND starts_at - $6::interval <= $5::timestamptz AND ends_at > $5::timestamptz "
            "ORDER BY starts_at",
            charge_point_id, connector_id, ReservationStatus.HELD.value, ReservationStatus.USED.value, now, lead,
        )
        return [_reservation(row) for row in rows]

    # Lấy các giữ chỗ no-show: còn 'held' nhưng đã quá `grace` kể từ giờ bắt đầu mà người đặt chưa sạc.
    # Tác vụ định kỳ dùng để chuyển chúng sang 'expired', nhả đầu sạc cho người khác.
    async def list_no_shows(self, now: datetime, grace: timedelta) -> list[Reservation]:
        rows = await self._pool.fetch(
            "SELECT * FROM reservations WHERE status = $1 AND starts_at + $3 <= $2 ORDER BY starts_at",
            ReservationStatus.HELD.value, now, grace,
        )
        return [_reservation(row) for row in rows]
