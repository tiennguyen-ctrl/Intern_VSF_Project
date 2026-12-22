"""Báo một sự kiện cho nhiều người nghe (Observer) mà không để một người nghe lỗi làm hỏng việc đã xong."""
import logging
from collections.abc import Awaitable, Callable, Iterable


async def notify_listeners[L](
    listeners: Iterable[L], call: Callable[[L], Awaitable[None]], *, logger: logging.Logger, event: str
) -> None:
    """Gọi `call` cho từng người nghe. Người nghe lỗi chỉ bị ghi nhật ký, những người còn lại vẫn được báo."""
    for listener in listeners:
        try:
            await call(listener)
        except Exception:  # ranh giới cuối: việc chính đã đổi trạng thái xong, lỗi của bên nghe chỉ được ghi lại
            logger.exception("Người nghe %r lỗi với sự kiện %s", listener, event)
