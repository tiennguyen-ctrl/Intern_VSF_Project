import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Protocol

logger = logging.getLogger(__name__)


class NoShowExpirer(Protocol):
    async def expire_no_shows(self) -> int: ...


async def run_expiry_loop(expirer: NoShowExpirer, interval_seconds: float) -> None:
    """Chạy mãi: chuyển giữ chỗ no-show sang hết hạn, nghỉ `interval_seconds`, rồi lặp lại.

    Chạy ngay lượt đầu để dọn phần tồn đọng sau lúc backend tắt. Dừng bằng cách hủy tác vụ (task.cancel()).
    """
    while True:
        await _expire_once(expirer)
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def running_expiry_loop(expirer: NoShowExpirer, interval_seconds: float) -> AsyncGenerator[None, None]:
    """Chạy vòng lặp ở nền trong khối `async with`, rồi hủy và chờ nó dừng hẳn khi ra khỏi khối."""
    task = asyncio.create_task(run_expiry_loop(expirer, interval_seconds))
    try:
        yield
    finally:
        task.cancel()
        # Chờ bằng asyncio.wait chứ không `await task`: nếu chính người gọi bị hủy lúc đang chờ,
        # lệnh hủy đó vẫn được truyền đi thay vì bị nuốt cùng với CancelledError của tác vụ nền.
        await asyncio.wait({task})


async def _expire_once(expirer: NoShowExpirer) -> None:
    # Bắt mọi lỗi của một lượt (ví dụ cơ sở dữ liệu chập chờn) để tác vụ nền không chết âm thầm;
    # lượt sau sẽ thử lại. Hủy tác vụ (CancelledError) không bị bắt ở đây nên vẫn dừng được.
    try:
        expired = await expirer.expire_no_shows()
    except Exception:
        logger.exception("Không chuyển được giữ chỗ no-show; sẽ thử lại ở lượt sau")
        return
    if expired:
        logger.info("Đã chuyển %d giữ chỗ no-show sang hết hạn", expired)
