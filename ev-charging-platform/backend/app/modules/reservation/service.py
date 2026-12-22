from collections.abc import Callable, Sequence
from contextlib import suppress
from datetime import datetime

from app.clock import utc_now
from app.modules.reservation.errors import (
    ConnectorReservedError,
    InvalidReservationStateError,
    InvalidTimeWindowError,
    TimeWindowProblem,
    TooManyReservationsError,
    UnpaidPenaltyError,
)
from app.modules.reservation.listeners import DebtCheck, NoDebts, ReservationEvents, ReservationListener
from app.modules.reservation.locks import SlotLock
from app.modules.reservation.models import NewReservation, Reservation, ReservationStatus
from app.modules.reservation.policy import ReservationPolicy
from app.modules.reservation.repository import ReservationRepository


class ReservationService:
    def __init__(
        self,
        repository: ReservationRepository,
        slot_lock: SlotLock,
        policy: ReservationPolicy,
        *,
        clock: Callable[[], datetime] = utc_now,
        listeners: Sequence[ReservationListener] = (),
        debts: DebtCheck = NoDebts(),
    ) -> None:
        self._repository = repository
        self._slot_lock = slot_lock
        self._policy = policy
        self._clock = clock
        self._events = ReservationEvents(listeners)
        self._debts = debts

    async def reserve(self, request: NewReservation) -> Reservation:
        now = self._clock()
        self._check_time_window(request, now)
        if await self._debts.has_unpaid_penalty(request.user_id):
            raise UnpaidPenaltyError(request.user_id)
        await self._check_active_limit(request.user_id, now)
        async with self._slot_lock.hold(request.charge_point_id, request.connector_id):
            return await self._repository.add(request)

    async def cancel(self, user_id: int, reservation_id: int) -> Reservation:
        reservation = await self._repository.get(user_id, reservation_id)
        if reservation.status is not ReservationStatus.HELD:
            raise InvalidReservationStateError(f"Giữ chỗ {reservation_id} đang ở trạng thái {reservation.status}")
        # Đổi có điều kiện: nếu giữa hai bước giữ chỗ bị đổi trạng thái, repository ném InvalidReservationStateError.
        cancelled = await self._repository.change_status(
            reservation_id, ReservationStatus.HELD, ReservationStatus.CANCELLED
        )
        if self._is_late_cancel(reservation):
            await self._events.late_cancel(cancelled)
        return cancelled

    async def list_mine(self, user_id: int) -> list[Reservation]:
        return await self._repository.list_for_user(user_id)

    async def expire_no_shows(self) -> int:
        """Chuyển các giữ chỗ no-show sang 'expired' để nhả đầu sạc; trả về số giữ chỗ đã chuyển."""
        expired = 0
        for reservation in await self._repository.list_no_shows(self._clock(), self._policy.no_show_grace):
            with suppress(InvalidReservationStateError):  # vừa bị hủy hoặc bắt đầu sạc giữa chừng: bỏ qua
                no_show = await self._repository.change_status(
                    reservation.id, ReservationStatus.HELD, ReservationStatus.EXPIRED
                )
                expired += 1
                await self._events.no_show(no_show)
        return expired

    async def claim_connector(self, user_id: int, charge_point_id: str, connector_id: int) -> None:
        """Người dùng bắt đầu sạc trên một đầu sạc.

        Có giữ chỗ của chính họ thì chuyển sang 'used'; đầu sạc đang thuộc giữ chỗ của người khác thì ném
        ConnectorReservedError; không có giữ chỗ nào thì cho qua (sạc như khách vãng lai).
        """
        current = await self._current(charge_point_id, connector_id)
        if not current:
            return
        mine = [r for r in current if r.user_id == user_id]
        if not mine:
            raise ConnectorReservedError(charge_point_id, connector_id)
        await self._mark_used(mine)

    async def _mark_used(self, own_reservations: list[Reservation]) -> None:
        held = [r for r in own_reservations if r.status is ReservationStatus.HELD]
        if held:  # đã 'used' thì đang sạc theo giữ chỗ rồi, không cần đổi gì
            await self._repository.change_status(held[0].id, ReservationStatus.HELD, ReservationStatus.USED)

    async def ensure_open_to_guests(self, charge_point_id: str, connector_id: int) -> None:
        """Khách không có tài khoản chỉ được sạc khi đầu sạc không thuộc giữ chỗ nào."""
        if await self._current(charge_point_id, connector_id):
            raise ConnectorReservedError(charge_point_id, connector_id)

    async def _current(self, charge_point_id: str, connector_id: int) -> list[Reservation]:
        # Dung sai hai phía bằng ân hạn: người đặt chỗ được đến sớm hoặc muộn tối đa ngần ấy phút.
        return await self._repository.list_current(
            charge_point_id, connector_id, self._clock(), self._policy.no_show_grace
        )

    def _is_late_cancel(self, reservation: Reservation) -> bool:
        """Hủy từ `late_cancel_window` trước giờ bắt đầu trở đi (kể cả sau giờ bắt đầu) là hủy muộn."""
        return self._clock() >= reservation.starts_at - self._policy.late_cancel_window

    async def _check_active_limit(self, user_id: int, now: datetime) -> None:
        mine = await self._repository.list_for_user(user_id)
        active = [r for r in mine if r.status is ReservationStatus.HELD and r.ends_at > now]
        if len(active) >= self._policy.max_active:
            raise TooManyReservationsError(self._policy.max_active)

    def _check_time_window(self, request: NewReservation, now: datetime) -> None:
        if request.starts_at.tzinfo is None or request.ends_at.tzinfo is None:
            raise InvalidTimeWindowError(TimeWindowProblem.NO_TIMEZONE)
        if request.starts_at < now:
            raise InvalidTimeWindowError(TimeWindowProblem.IN_THE_PAST)
        if request.starts_at > now + self._policy.max_advance:
            raise InvalidTimeWindowError(TimeWindowProblem.TOO_FAR_AHEAD)
        if request.ends_at <= request.starts_at:
            raise InvalidTimeWindowError(TimeWindowProblem.END_NOT_AFTER_START)
        if request.ends_at - request.starts_at > self._policy.max_duration:
            raise InvalidTimeWindowError(TimeWindowProblem.TOO_LONG)
