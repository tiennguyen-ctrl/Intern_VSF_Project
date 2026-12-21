import asyncio
import logging
from datetime import datetime, timedelta, UTC

import pytest

from app.modules.ocpp.authorization import StartAuthorizer
from app.modules.reservation.models import NewReservation, ReservationStatus
from tests.test_ocpp_endpoint import _call, _connect

TIME = "2026-12-20T10:00:00Z"


def register(accounts, name: str):
    return asyncio.run(accounts.register(f"{name}@example.com", "password-123", name))


def reserve_now(reservation_service, user, connector=1):
    """Giữ chỗ bắt đầu sau 5 phút nữa: đã trong khoảng được đến sớm, nên đang hiệu lực."""
    start = datetime.now(UTC) + timedelta(minutes=5)
    return asyncio.run(reservation_service.reserve(
        NewReservation(user.id, "CP001", connector, start, start + timedelta(hours=1))
    ))


def start_payload(id_tag: str, connector: int = 1) -> dict:
    return {"connectorId": connector, "idTag": id_tag, "meterStart": 100, "timestamp": TIME}


@pytest.fixture
def authorizer(accounts, reservation_service) -> StartAuthorizer:
    return StartAuthorizer(accounts, reservation_service)


def authorize(authorizer, id_tag, connector=1) -> bool:
    return asyncio.run(authorizer.authorize(id_tag, "CP001", connector))


def test_unknown_tag_is_a_guest_and_may_charge_when_nothing_is_reserved(authorizer):
    assert authorize(authorizer, "TAG1") is True


def test_unknown_tag_is_refused_on_a_reserved_connector_but_not_on_another(authorizer, accounts, reservation_service):
    reserve_now(reservation_service, register(accounts, "holder"))
    assert authorize(authorizer, "TAG1") is False
    assert authorize(authorizer, "TAG1", connector=2) is True


def test_holder_tag_is_accepted_and_the_reservation_becomes_used(
    authorizer, accounts, reservation_service, reservation_repository
):
    holder = register(accounts, "holder")
    reserve_now(reservation_service, holder)
    assert authorize(authorizer, holder.id_tag) is True
    assert reservation_repository.reservations[1].status is ReservationStatus.USED


def test_another_account_is_refused_and_the_reservation_stays_held(
    authorizer, accounts, reservation_service, reservation_repository
):
    reserve_now(reservation_service, register(accounts, "holder"))
    intruder = register(accounts, "intruder")
    assert authorize(authorizer, intruder.id_tag) is False
    assert reservation_repository.reservations[1].status is ReservationStatus.HELD


def test_refusal_is_logged_with_the_untrusted_tag_quoted(authorizer, accounts, reservation_service, caplog):
    reserve_now(reservation_service, register(accounts, "holder"))
    with caplog.at_level(logging.WARNING, logger="app.modules.ocpp.authorization"):
        authorize(authorizer, "TAG\n1")
    assert any("'TAG\\n1'" in record.getMessage() for record in caplog.records)


def test_holder_whose_reservation_changed_in_the_meantime_is_refused(
    authorizer, accounts, reservation_service, reservation_repository
):
    holder = register(accounts, "holder")
    reserve_now(reservation_service, holder)
    original = reservation_repository.list_current

    async def cancelled_after_listing(*args):
        found = await original(*args)
        reservation_repository.force_status(1, ReservationStatus.CANCELLED)
        return found

    reservation_repository.list_current = cancelled_after_listing
    assert authorize(authorizer, holder.id_tag) is False
    assert reservation_repository.reservations[1].status is ReservationStatus.CANCELLED


def test_ocpp_start_transaction_by_the_holder_is_accepted_and_saved(
    client, accounts, reservation_service, reservation_repository, session_repository
):
    holder = register(accounts, "holder")
    reserve_now(reservation_service, holder)
    with _connect(client) as ws:
        reply = _call(ws, "StartTransaction", start_payload(holder.id_tag))
    assert reply[2] == {"transactionId": 1, "idTagInfo": {"status": "Accepted"}}
    assert len(session_repository.sessions) == 1
    assert reservation_repository.reservations[1].status is ReservationStatus.USED


def test_ocpp_start_transaction_by_someone_else_is_blocked_and_no_session_is_created(
    client, accounts, reservation_service, session_repository
):
    reserve_now(reservation_service, register(accounts, "holder"))
    with _connect(client) as ws:
        reply = _call(ws, "StartTransaction", start_payload("TAG1"))
    assert reply[0] == 3  # vẫn là CALLRESULT: bị từ chối ở mức nghiệp vụ, không phải lỗi giao thức
    assert reply[2] == {"transactionId": 0, "idTagInfo": {"status": "Blocked"}}
    assert session_repository.sessions == {}


def test_malformed_start_transaction_does_not_touch_the_reservation(
    client, accounts, reservation_service, reservation_repository
):
    holder = register(accounts, "holder")
    reserve_now(reservation_service, holder)
    bad = {**start_payload(holder.id_tag), "meterStart": "không phải số"}
    with _connect(client) as ws:
        reply = _call(ws, "StartTransaction", bad)
    assert reply[0] == 4 and reply[2] == "FormationViolation"
    assert reservation_repository.reservations[1].status is ReservationStatus.HELD
