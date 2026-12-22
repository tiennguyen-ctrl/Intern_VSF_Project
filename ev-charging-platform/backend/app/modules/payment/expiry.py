import logging
from contextlib import AbstractAsyncContextManager
from typing import Protocol

from app.periodic import running_periodic

logger = logging.getLogger(__name__)


class OrderExpirer(Protocol):
    async def expire_overdue(self) -> int: ...


def running_order_expiry(expirer: OrderExpirer, interval_seconds: float) -> AbstractAsyncContextManager[None]:
    """Chạy ở nền trong khối `async with`: định kỳ chuyển đơn thanh toán quá hạn sang 'expired'."""
    return running_periodic(
        expirer.expire_overdue,
        interval_seconds,
        logger=logger,
        failure_message="Không chuyển được đơn thanh toán quá hạn; sẽ thử lại ở lượt sau",
        progress_message=lambda count: f"Đã chuyển {count} đơn thanh toán quá hạn sang hết hạn",
    )
