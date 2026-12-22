import asyncio
import logging

from app.modules.payment.expiry import running_order_expiry

INTERVAL = 0.01
PATIENCE = 2.0


class ScriptedExpirer:
    def __init__(self, *outcomes) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self._progress = asyncio.Event()

    async def expire_overdue(self) -> int:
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


def run_for(expirer, calls: int) -> int:
    """Chạy vòng lặp đến khi đủ `calls` lượt, rồi trả số lượt tại lúc ra khỏi khối (sau đó phải không tăng nữa)."""
    at_exit = []

    async def scenario():
        async with running_order_expiry(expirer, INTERVAL):
            await expirer.wait_for_calls(calls)
        at_exit.append(expirer.calls)
        await asyncio.sleep(0.05)

    asyncio.run(scenario())
    assert expirer.calls == at_exit[0]  # đã dừng hẳn
    return at_exit[0]


def test_overdue_orders_are_expired_repeatedly_and_the_loop_stops_with_the_block():
    assert run_for(ScriptedExpirer(), 3) >= 3


def test_a_failed_round_is_logged_and_the_next_round_still_runs(caplog):
    expirer = ScriptedExpirer(ConnectionError("database down"), 2)
    with caplog.at_level(logging.INFO, logger="app.modules.payment.expiry"):
        run_for(expirer, 2)
    assert [r.exc_info[0] for r in caplog.records if r.levelno == logging.ERROR] == [ConnectionError]
    assert any("2 đơn thanh toán" in r.getMessage() for r in caplog.records)
