import asyncio
import logging

import pytest

from app.modules.reservation.expiry import run_expiry_loop, running_expiry_loop

INTERVAL = 0.01
PATIENCE = 2.0  # chờ tối đa bao lâu một sự kiện đáng lẽ phải xảy ra; quá hạn nghĩa là test hỏng, không phải chậm


class ScriptedExpirer:
    """Mỗi lượt trả về (hoặc ném) phần tử kế tiếp trong `outcomes`; hết thì trả 0."""

    def __init__(self, *outcomes) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self._progress = asyncio.Event()

    async def expire_no_shows(self) -> int:
        self.calls += 1
        self._progress.set()
        outcome = self.outcomes.pop(0) if self.outcomes else 0
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    async def wait_for_calls(self, count: int) -> None:
        while self.calls < count:
            self._progress.clear()
            await asyncio.wait_for(self._progress.wait(), PATIENCE)


async def stop(task: asyncio.Task) -> None:
    """Hủy tác vụ và chắc chắn nó dừng; hết hạn chờ nghĩa là vòng lặp đã nuốt lệnh hủy."""
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=PATIENCE)


async def run_until(expirer, calls: int, interval: float = INTERVAL) -> None:
    """Chạy vòng lặp đến khi `expirer` được gọi đủ `calls` lượt thì dừng."""
    task = asyncio.create_task(run_expiry_loop(expirer, interval))
    await expirer.wait_for_calls(calls)
    await stop(task)


def test_first_round_runs_immediately_even_with_a_long_interval():
    expirer = ScriptedExpirer()
    asyncio.run(run_until(expirer, 1, interval=3600))
    assert expirer.calls == 1


def test_rounds_repeat_until_cancelled():
    expirer = ScriptedExpirer()
    asyncio.run(run_until(expirer, 3))
    assert expirer.calls >= 3


def test_no_more_rounds_after_cancel():
    expirer = ScriptedExpirer()
    calls_after_stop = []

    async def scenario():
        await run_until(expirer, 2)
        calls_after_stop.append(expirer.calls)
        await asyncio.sleep(0.05)  # nếu vòng lặp còn chạy thì số lượt sẽ tăng

    asyncio.run(scenario())
    assert expirer.calls == calls_after_stop[0]


def test_a_failed_round_is_logged_and_the_next_round_still_runs(caplog):
    expirer = ScriptedExpirer(ConnectionError("database down"), 2)
    with caplog.at_level(logging.INFO, logger="app.modules.reservation.expiry"):
        asyncio.run(run_until(expirer, 2))
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1 and errors[0].exc_info[0] is ConnectionError
    assert any("2 giữ chỗ" in r.getMessage() for r in caplog.records)


def test_only_rounds_that_expired_something_are_logged_at_info(caplog):
    with caplog.at_level(logging.INFO, logger="app.modules.reservation.expiry"):
        asyncio.run(run_until(ScriptedExpirer(0, 0, 3, 0), 4))
    infos = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert infos == ["Đã chuyển 3 giữ chỗ no-show sang hết hạn"]


class BlockingExpirer:
    """Lượt chạy treo mãi cho đến khi bị hủy; `entered` báo lượt đã bắt đầu."""

    def __init__(self) -> None:
        self.calls = 0
        self.entered = asyncio.Event()

    async def expire_no_shows(self) -> int:
        self.calls += 1
        self.entered.set()
        await asyncio.sleep(3600)
        return 0


def test_cancel_during_a_round_stops_the_loop_instead_of_being_swallowed():
    expirer = BlockingExpirer()

    async def scenario():
        task = asyncio.create_task(run_expiry_loop(expirer, INTERVAL))
        await asyncio.wait_for(expirer.entered.wait(), PATIENCE)
        await stop(task)

    asyncio.run(scenario())
    assert expirer.calls == 1  # chỉ một lượt, và vòng lặp đã dừng


def test_running_expiry_loop_runs_inside_the_block_and_stops_after_it():
    expirer = ScriptedExpirer()
    calls_at_exit = []

    async def scenario():
        async with running_expiry_loop(expirer, INTERVAL):
            await expirer.wait_for_calls(2)
        calls_at_exit.append(expirer.calls)
        await asyncio.sleep(0.05)  # nếu tác vụ còn chạy thì số lượt sẽ tăng

    asyncio.run(scenario())
    assert expirer.calls == calls_at_exit[0]


def test_running_expiry_loop_also_stops_when_the_block_fails():
    expirer = ScriptedExpirer()
    calls_at_exit = []

    async def scenario():
        with pytest.raises(RuntimeError):
            async with running_expiry_loop(expirer, INTERVAL):
                await expirer.wait_for_calls(1)
                raise RuntimeError("khởi động giữa chừng bị lỗi")
        calls_at_exit.append(expirer.calls)
        await asyncio.sleep(0.05)

    asyncio.run(scenario())
    assert expirer.calls == calls_at_exit[0]


class SlowToStop:
    """Lượt đang chạy cần một lúc mới dừng sau khi bị hủy (như đang dọn dẹp)."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.stopping = asyncio.Event()

    async def expire_no_shows(self) -> int:
        self.entered.set()
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            self.stopping.set()
            await asyncio.sleep(0.2)
            raise
        return 0


def test_cancelling_the_caller_while_the_loop_is_stopping_is_not_swallowed():
    expirer = SlowToStop()

    async def scenario():
        async def caller():
            async with running_expiry_loop(expirer, INTERVAL):
                await expirer.entered.wait()

        outer = asyncio.create_task(caller())
        await asyncio.wait_for(expirer.stopping.wait(), PATIENCE)  # caller đang chờ vòng lặp dừng
        outer.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(outer, PATIENCE)

    asyncio.run(scenario())
