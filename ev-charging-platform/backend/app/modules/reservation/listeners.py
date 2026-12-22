import logging
from collections.abc import Sequence
from typing import Protocol

from app.events import notify_listeners
from app.modules.reservation.models import Reservation

logger = logging.getLogger(__name__)


class ReservationListener(Protocol):
    """Nơi khác (ví dụ thanh toán) muốn biết khi giữ chỗ kết thúc theo cách đáng phạt; giữ chỗ không biết họ làm gì."""

    async def on_late_cancel(self, reservation: Reservation) -> None: ...
    async def on_no_show(self, reservation: Reservation) -> None: ...


class DebtCheck(Protocol):
    """Hỏi bên thanh toán xem người dùng còn khoản phạt nào chưa trả không; giữ chỗ chỉ cần biết có hay không."""

    async def has_unpaid_penalty(self, user_id: int) -> bool: ...


class NoDebts:
    """Mặc định khi không nối với thanh toán: không ai nợ."""

    async def has_unpaid_penalty(self, user_id: int) -> bool:
        return False


class ReservationEvents:
    """Báo từng sự kiện cho mọi người nghe; lỗi của người nghe chỉ được ghi lại (xem `notify_listeners`)."""

    def __init__(self, listeners: Sequence[ReservationListener] = ()) -> None:
        self._listeners = tuple(listeners)

    async def late_cancel(self, reservation: Reservation) -> None:
        await notify_listeners(
            self._listeners, lambda listener: listener.on_late_cancel(reservation),
            logger=logger, event=f"hủy muộn của giữ chỗ {reservation.id}",
        )

    async def no_show(self, reservation: Reservation) -> None:
        await notify_listeners(
            self._listeners, lambda listener: listener.on_no_show(reservation),
            logger=logger, event=f"no-show của giữ chỗ {reservation.id}",
        )
