"""Chạy một việc định kỳ ở nền (ví dụ chuyển giữ chỗ no-show, đơn quá hạn sang 'expired') và dừng nó gọn gàng."""
import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

# Một lượt của việc định kỳ; trả về số mục đã xử lý.
Job = Callable[[], Awaitable[int]]


async def run_periodic(
    job: Job,
    interval_seconds: float,
    *,
    logger: logging.Logger,
    failure_message: str,
    progress_message: Callable[[int], str],
) -> None:
    """Chạy mãi: làm một lượt, nghỉ `interval_seconds`, rồi lặp lại.

    Chạy ngay lượt đầu để dọn phần tồn đọng sau lúc backend tắt. Dừng bằng cách hủy tác vụ (task.cancel()).
    """
    while True:
        await _run_once(job, logger, failure_message, progress_message)
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def running_periodic(
    job: Job,
    interval_seconds: float,
    *,
    logger: logging.Logger,
    failure_message: str,
    progress_message: Callable[[int], str],
) -> AsyncGenerator[None, None]:
    """Chạy vòng lặp ở nền trong khối `async with`, rồi hủy và chờ nó dừng hẳn khi ra khỏi khối."""
    task = asyncio.create_task(
        run_periodic(
            job, interval_seconds, logger=logger, failure_message=failure_message, progress_message=progress_message
        )
    )
    try:
        yield
    finally:
        task.cancel()
        # Chờ bằng asyncio.wait chứ không `await task`: nếu chính người gọi bị hủy lúc đang chờ,
        # lệnh hủy đó vẫn được truyền đi thay vì bị nuốt cùng với CancelledError của tác vụ nền.
        await asyncio.wait({task})


async def _run_once(
    job: Job, logger: logging.Logger, failure_message: str, progress_message: Callable[[int], str]
) -> None:
    # Bắt mọi lỗi của một lượt (ví dụ cơ sở dữ liệu chập chờn) để tác vụ nền không chết âm thầm;
    # lượt sau sẽ thử lại. Hủy tác vụ (CancelledError) không bị bắt ở đây nên vẫn dừng được.
    try:
        processed = await job()
    except Exception:
        logger.exception(failure_message)
        return
    if processed:
        logger.info(progress_message(processed))
