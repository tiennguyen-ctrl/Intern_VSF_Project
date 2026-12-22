import logging
from collections.abc import Sequence
from typing import Protocol

from app.events import notify_listeners
from app.modules.session.models import ChargingSession

logger = logging.getLogger(__name__)


class SessionListener(Protocol):
    """Nơi khác (ví dụ thanh toán) muốn biết khi một phiên sạc dừng; phiên sạc không biết họ làm gì."""

    async def on_session_stopped(self, session: ChargingSession) -> None: ...


class SessionEvents:
    """Báo sự kiện phiên sạc cho mọi người nghe; lỗi của người nghe chỉ được ghi lại (xem `notify_listeners`)."""

    def __init__(self, listeners: Sequence[SessionListener] = ()) -> None:
        self._listeners = tuple(listeners)

    async def stopped(self, session: ChargingSession) -> None:
        await notify_listeners(
            self._listeners, lambda listener: listener.on_session_stopped(session),
            logger=logger, event=f"phiên sạc {session.transaction_id} dừng",
        )
