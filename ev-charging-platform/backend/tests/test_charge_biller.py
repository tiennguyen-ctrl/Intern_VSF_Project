import asyncio
import logging

import pytest

from app.modules.ledger.models import TransferKind
from app.modules.payment.billing import ChargeBiller
from app.modules.payment.models import OrderStatus
from app.modules.payment.tariff import TariffPolicy
from app.modules.session.models import NewSession, SessionStop
from app.modules.session.service import SessionService
from tests.fakes import InMemorySessionRepository
from tests.reservation_service.support import NOW, at

TARIFF = TariffPolicy(price_per_kwh=3_500)


@pytest.fixture
def driver(accounts):
    """Người dùng thật; idTag của họ là 'U<id>'."""
    return asyncio.run(accounts.register("driver@example.com", "password-123", "Driver"))


@pytest.fixture
def sessions(accounts, payments) -> SessionService:
    return SessionService(InMemorySessionRepository(), listeners=[ChargeBiller(accounts, payments, TARIFF)])


def charge(sessions, id_tag, meter_start=0, meter_stop=10_000) -> int:
    """Chạy một phiên sạc từ lúc bắt đầu đến lúc dừng; trả về mã giao dịch."""
    transaction_id = asyncio.run(sessions.start(NewSession("CP001", 1, id_tag, meter_start, NOW)))
    asyncio.run(sessions.stop(SessionStop("CP001", transaction_id, meter_stop, at(9), "Local")))
    return transaction_id


def orders_of(payments, user_id):
    return asyncio.run(payments.list_mine(user_id))


def test_a_finished_session_creates_a_pending_charge_for_the_owner_of_the_id_tag(sessions, payments, driver):
    transaction_id = charge(sessions, driver.id_tag, meter_stop=10_000)  # 10 kWh
    (order,) = orders_of(payments, driver.id)
    assert (order.kind, order.amount, order.status) == (TransferKind.CHARGE, 35_000, OrderStatus.PENDING)
    assert order.source_key == f"session:{transaction_id}"


def test_the_amount_follows_the_energy_and_rounds_up(sessions, payments, driver):
    charge(sessions, driver.id_tag, meter_start=1_000, meter_stop=13_345)  # 12.345 Wh
    assert [o.amount for o in orders_of(payments, driver.id)] == [43_208]


def test_a_repeated_stop_does_not_bill_twice_and_keeps_the_first_amount(sessions, payments, driver):
    transaction_id = charge(sessions, driver.id_tag, meter_stop=10_000)
    asyncio.run(sessions.stop(SessionStop("CP001", transaction_id, 99_999, at(10), "Other")))
    (order,) = orders_of(payments, driver.id)
    assert order.amount == 35_000


def test_each_session_gets_its_own_order(sessions, payments, driver):
    charge(sessions, driver.id_tag, meter_stop=10_000)
    charge(sessions, driver.id_tag, meter_stop=2_000)
    assert sorted(o.amount for o in orders_of(payments, driver.id)) == [7_000, 35_000]


def test_a_guest_session_creates_no_order_for_anyone(sessions, payments, driver, caplog):
    with caplog.at_level(logging.INFO):
        charge(sessions, "TAG1")
    assert orders_of(payments, driver.id) == []
    assert any("không thuộc tài khoản nào" in record.getMessage() for record in caplog.records)


def test_a_session_that_used_no_energy_costs_nothing(sessions, payments, driver):
    charge(sessions, driver.id_tag, meter_start=500, meter_stop=500)
    assert orders_of(payments, driver.id) == []


def test_a_meter_that_went_backwards_is_not_billed_and_is_logged(sessions, payments, driver, caplog):
    with caplog.at_level(logging.WARNING):
        charge(sessions, driver.id_tag, meter_start=5_000, meter_stop=100)
    assert orders_of(payments, driver.id) == []
    assert any("số đo lùi" in record.getMessage() for record in caplog.records)
