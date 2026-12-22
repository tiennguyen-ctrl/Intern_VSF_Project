import asyncio
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI

import app.main as main
from app.modules.payment.service import PaymentService
from app.modules.reservation.service import ReservationService


started_with: list = []  # (service, chu kỳ) mà lifespan truyền cho vòng lặp no-show
started_with_orders: list = []  # như trên, cho vòng lặp đơn thanh toán quá hạn


class FakeResource:
    def __init__(self, name: str, events: list[str]) -> None:
        self._name = name
        self._events = events

    async def execute(self, *_args) -> None:  # dùng cho mark_all_offline của pool
        return None

    async def close(self) -> None:
        self._events.append(f"{self._name} closed")

    aclose = close


@pytest.fixture
def events(monkeypatch) -> list[str]:
    log: list[str] = []
    started_with.clear()
    started_with_orders.clear()

    async def fake_pool(_url):
        return FakeResource("pool", log)

    async def fake_redis(_url):
        return FakeResource("redis", log)

    @asynccontextmanager
    async def fake_expiry_loop(expirer, interval_seconds):
        log.append("expiry started")
        started_with.append((expirer, interval_seconds))
        try:
            yield
        finally:
            log.append("expiry stopped")

    monkeypatch.setattr(main, "create_pool", fake_pool)
    monkeypatch.setattr(main, "create_redis", fake_redis)
    @asynccontextmanager
    async def fake_order_expiry(expirer, interval_seconds):
        log.append("order expiry started")
        started_with_orders.append((expirer, interval_seconds))
        try:
            yield
        finally:
            log.append("order expiry stopped")

    monkeypatch.setattr(main, "running_expiry_loop", fake_expiry_loop)
    monkeypatch.setattr(main, "running_order_expiry", fake_order_expiry)
    monkeypatch.setattr(main.settings, "admin_email", None)
    return log


def test_lifespan_stops_the_expiry_loop_before_closing_redis_and_pool(events):
    async def run():
        application = FastAPI()
        async with main.lifespan(application):
            assert application.state.pool and application.state.redis
            assert events == ["expiry started", "order expiry started"]

    asyncio.run(run())
    assert events == [
        "expiry started", "order expiry started", "order expiry stopped", "expiry stopped",
        "redis closed", "pool closed",
    ]


def test_lifespan_gives_the_expiry_loop_a_reservation_service_and_the_configured_interval(events):
    async def run():
        async with main.lifespan(FastAPI()):
            pass

    asyncio.run(run())
    (service, interval), = started_with
    assert isinstance(service, ReservationService)
    assert interval == main.settings.reservation_expiry_interval_seconds


def test_lifespan_gives_the_order_expiry_loop_a_payment_service_and_the_configured_interval(events):
    async def run():
        async with main.lifespan(FastAPI()):
            pass

    asyncio.run(run())
    (service, interval), = started_with_orders
    assert isinstance(service, PaymentService)
    assert interval == main.settings.payment_expiry_interval_seconds


def test_lifespan_closes_pool_when_redis_fails_to_start(events, monkeypatch):
    async def failing_redis(_url):
        raise ConnectionError("redis down")

    monkeypatch.setattr(main, "create_redis", failing_redis)

    async def run():
        async with main.lifespan(FastAPI()):
            pass

    with pytest.raises(ConnectionError):
        asyncio.run(run())
    assert events == ["pool closed"]  # vòng lặp no-show chưa kịp chạy vì Redis lỗi
