import logging
from contextlib import AbstractAsyncContextManager
from typing import Protocol

from app.periodic import run_periodic, running_periodic

logger = logging.getLogger(__name__)

FAILURE = "Không chuyển được giữ chỗ no-show; sẽ thử lại ở lượt sau"


class NoShowExpirer(Protocol):
    async def expire_no_shows(self) -> int: ...


def _progress(count: int) -> str:
    return f"Đã chuyển {count} giữ chỗ no-show sang hết hạn"


async def run_expiry_loop(expirer: NoShowExpirer, interval_seconds: float) -> None:
    """Chạy mãi: chuyển giữ chỗ no-show sang hết hạn mỗi `interval_seconds`. Dừng bằng cách hủy tác vụ."""
    await run_periodic(
        expirer.expire_no_shows, interval_seconds, logger=logger, failure_message=FAILURE, progress_message=_progress
    )


def running_expiry_loop(expirer: NoShowExpirer, interval_seconds: float) -> AbstractAsyncContextManager[None]:
    """Chạy vòng lặp ở nền trong khối `async with`, rồi dừng hẳn khi ra khỏi khối."""
    return running_periodic(
        expirer.expire_no_shows, interval_seconds, logger=logger, failure_message=FAILURE, progress_message=_progress
    )
