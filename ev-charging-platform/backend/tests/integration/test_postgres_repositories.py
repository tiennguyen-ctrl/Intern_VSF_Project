from datetime import datetime, timedelta, UTC

import pytest

from app.modules.account.errors import DuplicateEmailError, UserNotFoundError
from app.modules.account.repository import PostgresAccountRepository
from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError
from app.modules.device.models import (
    ERROR_CODE_NONE,
    ConnectionState,
    ConnectorSpec,
    ConnectorState,
    ConnectorStatus,
    ConnectorType,
    NewChargePoint,
)
from app.modules.device.repository import PostgresChargePointRepository
from app.modules.reservation.errors import (
    ConnectorReservedError,
    InvalidReservationStateError,
    ReservationNotFoundError,
    SlotTakenError,
)
from app.modules.reservation.models import NewReservation, ReservationStatus
from app.modules.reservation.repository import PostgresReservationRepository
from app.modules.reservation.service import ReservationService
from app.modules.session.errors import UnknownTransactionError
from app.modules.session.models import MeterSample, NewSession, SessionStop
from app.modules.session.repository import PostgresSessionRepository
from app.modules.station.repository import PostgresStationRepository
from app.modules.vehicle.errors import VehicleNotFoundError
from app.modules.vehicle.repository import PostgresVehicleRepository
from tests.fakes import InMemorySlotLock
from tests.policy import POLICY
from tests.integration.conftest import requires_services

pytestmark = requires_services
NOW = datetime(2026, 12, 22, 10, tzinfo=UTC)


def new_charge_point(env, suffix="1", connectors=None) -> NewChargePoint:
    specs = connectors if connectors is not None else [ConnectorSpec(1, ConnectorType.CCS2, 100.0)]
    return NewChargePoint(env.charge_point_id(suffix), "hash", 21.03, 105.85, specs)


def test_charge_point_is_stored_with_connectors_and_rejects_duplicates(run_integration):
    async def scenario(env):
        repo = PostgresChargePointRepository(env.pool)
        specs = [ConnectorSpec(1, ConnectorType.CCS2, 100.0), ConnectorSpec(2, ConnectorType.TYPE2, 22.0)]
        await repo.add(new_charge_point(env, connectors=specs))
        rows = await env.pool.fetch(
            "SELECT connector_id, status, error_code, connector_type, max_power_kw FROM connectors "
            "WHERE charge_point_id = $1 ORDER BY connector_id", env.charge_point_id(),
        )
        columns = ("connector_id", "status", "error_code", "connector_type", "max_power_kw")
        assert [tuple(r[c] for c in columns) for r in rows] == [
            (1, ConnectorState.UNAVAILABLE.value, ERROR_CODE_NONE, "CCS2", 100.0),
            (2, ConnectorState.UNAVAILABLE.value, ERROR_CODE_NONE, "Type2", 22.0),
        ]
        with pytest.raises(DuplicateChargePointError):
            await repo.add(new_charge_point(env))
        assert await repo.get_auth_key_hash(env.charge_point_id()) == "hash"
        with pytest.raises(ChargePointNotFoundError):
            await repo.get_auth_key_hash(env.charge_point_id("missing"))

    run_integration(scenario)


def test_failed_insert_leaves_no_half_registered_charge_point(run_integration):
    async def scenario(env):
        repo = PostgresChargePointRepository(env.pool)
        twice = [ConnectorSpec(1, ConnectorType.CCS2, 50.0), ConnectorSpec(1, ConnectorType.TYPE2, 22.0)]
        with pytest.raises(DuplicateChargePointError):
            await repo.add(new_charge_point(env, connectors=twice))
        assert await env.pool.fetchval("SELECT count(*) FROM charge_points WHERE id = $1", env.charge_point_id()) == 0

    run_integration(scenario)


def test_connection_state_boot_info_and_connector_status(run_integration):
    async def scenario(env):
        repo = PostgresChargePointRepository(env.pool)
        await repo.add(new_charge_point(env))
        cp = env.charge_point_id()
        await repo.set_connection(cp, True, NOW)
        await repo.save_boot_info(cp, "Vendor", "Model")
        status = ConnectorStatus(cp, 1, "Charging", "NoError", NOW)
        await repo.save_connector_status(status)
        faulted = ConnectorStatus(cp, 1, "Faulted", "GroundFailure", NOW)
        await repo.save_connector_status(faulted)  # ghi đè, không nhân đôi
        mine = next(c for c in await repo.list_all() if c.id == cp)
        assert (mine.connection, mine.vendor, mine.model) == (ConnectionState.ONLINE, "Vendor", "Model")
        assert mine.last_seen == NOW
        row = await env.pool.fetchrow("SELECT status, error_code FROM connectors WHERE charge_point_id = $1", cp)
        assert (row["status"], row["error_code"]) == ("Faulted", "GroundFailure")
        await repo.set_all_offline()
        assert next(c for c in await repo.list_all() if c.id == cp).connection is ConnectionState.OFFLINE

    run_integration(scenario)


def test_station_search_lists_only_online_available_connectors_with_location(run_integration):
    async def scenario(env):
        devices, stations = PostgresChargePointRepository(env.pool), PostgresStationRepository(env.pool)
        both = [ConnectorSpec(1, ConnectorType.CCS2, 100.0), ConnectorSpec(2, ConnectorType.TYPE2, 22.0)]
        await devices.add(new_charge_point(env, "1", both))
        await devices.add(NewChargePoint(env.charge_point_id("2"), "h", None, None, both[:1]))  # chưa có vị trí

        def mine(ports):
            own = [p for p in ports if p.charge_point_id.startswith(env.prefix)]
            return sorted((p.charge_point_id, p.connector_id) for p in own)

        cp1, cp2 = env.charge_point_id("1"), env.charge_point_id("2")
        assert mine(await stations.list_free_ports()) == []  # offline và đầu sạc còn Unavailable
        for cp in (cp1, cp2):
            await devices.set_connection(cp, True, NOW)
            await env.pool.execute("UPDATE connectors SET status = 'Available' WHERE charge_point_id = $1", cp)
        assert mine(await stations.list_free_ports()) == [(cp1, 1), (cp1, 2)]  # trụ không có vị trí bị loại
        await env.pool.execute(
            "UPDATE connectors SET status = 'Charging' WHERE charge_point_id = $1 AND connector_id = 1", cp1
        )
        assert mine(await stations.list_free_ports()) == [(cp1, 2)]
        await devices.set_connection(cp1, False, NOW)
        assert mine(await stations.list_free_ports()) == []

    run_integration(scenario)


def test_reservations_overlap_ownership_and_no_shows(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point(connectors=2)
        owner, other = await env.add_user("a"), await env.add_user("b")
        repo = PostgresReservationRepository(env.pool)

        def slot(user, start_h, end_h, connector=1, charge_point=cp):
            return NewReservation(user, charge_point, connector, NOW.replace(hour=start_h), NOW.replace(hour=end_h))

        first = await repo.add(slot(owner, 10, 11))
        assert first.status is ReservationStatus.HELD
        with pytest.raises(SlotTakenError):
            await repo.add(slot(other, 10, 11))  # trùng hẳn
        with pytest.raises(SlotTakenError):
            await repo.add(slot(other, 9, 12))  # bao trùm
        await repo.add(slot(other, 11, 12))  # liền kề
        await repo.add(slot(other, 10, 11, connector=2))  # đầu sạc khác
        with pytest.raises(ChargePointNotFoundError):
            await repo.add(slot(other, 10, 11, connector=9))
        assert (await repo.get(owner, first.id)).id == first.id
        with pytest.raises(ReservationNotFoundError):
            await repo.get(other, first.id)  # của người khác
        assert [r.id for r in await repo.list_for_user(owner)] == [first.id]
        grace = timedelta(minutes=15)
        assert first.id in {r.id for r in await repo.list_no_shows(NOW.replace(hour=10, minute=15), grace)}
        assert first.id not in {r.id for r in await repo.list_no_shows(NOW.replace(hour=10, minute=14), grace)}
        assert await repo.list_no_shows(NOW.replace(hour=9), grace) == []
        held, cancelled_status = ReservationStatus.HELD, ReservationStatus.CANCELLED
        cancelled = await repo.change_status(first.id, held, cancelled_status)
        assert cancelled.status is cancelled_status
        with pytest.raises(InvalidReservationStateError):  # đã hủy rồi, không ghi đè nữa
            await repo.change_status(first.id, held, ReservationStatus.USED)
        assert (await repo.get(owner, first.id)).status is cancelled_status
        assert first.id not in {r.id for r in await repo.list_no_shows(NOW.replace(hour=11, minute=30), grace)}
        await repo.add(slot(other, 10, 11))  # đặt lại sau khi hủy
        with pytest.raises(InvalidReservationStateError):
            await repo.change_status(10**9, held, ReservationStatus.USED)

    run_integration(scenario)


def test_a_reservation_in_use_still_blocks_the_slot_but_cancelled_and_expired_do_not(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point(connectors=1)
        owner, other = await env.add_user("a"), await env.add_user("b")
        repo = PostgresReservationRepository(env.pool)
        held, used = ReservationStatus.HELD, ReservationStatus.USED

        def window(user, start_h, end_h):
            return NewReservation(user, cp, 1, NOW.replace(hour=start_h), NOW.replace(hour=end_h))

        first = await repo.add(window(owner, 10, 12))
        await repo.change_status(first.id, held, used)  # bắt đầu sạc
        with pytest.raises(SlotTakenError):
            await repo.add(window(other, 11, 13))  # đầu sạc đang bận, không đặt chồng được
        assert (await repo.add(window(other, 12, 13))).status is held  # liền kề thì được
        await env.pool.execute("UPDATE reservations SET status = 'expired' WHERE id = $1", first.id)
        assert (await repo.add(window(owner, 10, 11))).status is held  # đã nhả thì đặt lại được

    run_integration(scenario)


def test_claiming_a_connector_against_the_real_database(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point(connectors=2)
        holder, other = await env.add_user("a"), await env.add_user("b")
        repo = PostgresReservationRepository(env.pool)
        clock = [NOW - timedelta(hours=1)]
        service = ReservationService(repo, InMemorySlotLock(), POLICY, clock=lambda: clock[0])
        reservation = await service.reserve(NewReservation(holder, cp, 1, NOW, NOW + timedelta(hours=1)))

        lead = POLICY.no_show_grace
        clock[0] = NOW - lead - timedelta(minutes=1)  # sớm hơn dung sai: chưa tính
        assert await repo.list_current(cp, 1, clock[0], lead) == []
        clock[0] = NOW - lead  # đúng mép dung sai đến sớm
        assert [r.id for r in await repo.list_current(cp, 1, clock[0], lead)] == [reservation.id]
        clock[0] = NOW + timedelta(hours=1)  # đúng giờ kết thúc: hết hiệu lực
        assert await repo.list_current(cp, 1, clock[0], lead) == []

        clock[0] = NOW + timedelta(minutes=5)
        with pytest.raises(ConnectorReservedError):
            await service.claim_connector(other, cp, 1)
        with pytest.raises(ConnectorReservedError):
            await service.ensure_open_to_guests(cp, 1)
        await service.ensure_open_to_guests(cp, 2)  # đầu sạc khác thì tự do
        await service.claim_connector(holder, cp, 1)
        assert (await repo.get(holder, reservation.id)).status is ReservationStatus.USED
        with pytest.raises(ConnectorReservedError):  # đang sạc theo giữ chỗ nên vẫn đóng với người khác
            await service.claim_connector(other, cp, 1)

    run_integration(scenario)


def test_expire_no_shows_updates_the_real_database(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point(connectors=2)
        owner = await env.add_user("a")
        repo = PostgresReservationRepository(env.pool)
        clock = [NOW - timedelta(hours=1)]
        service = ReservationService(repo, InMemorySlotLock(), POLICY, clock=lambda: clock[0])
        no_show = await service.reserve(NewReservation(owner, cp, 1, NOW, NOW + timedelta(hours=1)))
        cancelled = await service.reserve(NewReservation(owner, cp, 2, NOW, NOW + timedelta(hours=1)))
        await service.cancel(owner, cancelled.id)

        clock[0] = NOW + timedelta(minutes=14)
        assert await service.expire_no_shows() == 0
        clock[0] = NOW + timedelta(minutes=15)
        assert await service.expire_no_shows() == 1
        assert await service.expire_no_shows() == 0  # chạy lại không đổi gì
        assert (await repo.get(owner, no_show.id)).status is ReservationStatus.EXPIRED
        assert (await repo.get(owner, cancelled.id)).status is ReservationStatus.CANCELLED
        # khung giờ đã nhả: người khác đặt được phần còn lại
        other = await env.add_user("b")
        later = NewReservation(other, cp, 1, NOW + timedelta(minutes=30), NOW + timedelta(hours=1))
        again = await service.reserve(later)
        assert again.status is ReservationStatus.HELD

    run_integration(scenario)


def test_accounts(run_integration):
    async def scenario(env):
        repo = PostgresAccountRepository(env.pool)
        user = await repo.add_user(env.email(), "hash", "An", "user")
        with pytest.raises(DuplicateEmailError):
            await repo.add_user(env.email(), "hash2", "Khác", "user")
        assert (await repo.get_user_by_email(env.email())).id == user.id
        assert user.id_tag == f"U{user.id}"  # cột sinh tự động trong cơ sở dữ liệu
        assert (await repo.get_user_by_id_tag(user.id_tag)).id == user.id
        with pytest.raises(UserNotFoundError):
            await repo.get_user_by_id_tag("TAG1")
        with pytest.raises(UserNotFoundError):
            await repo.get_user_by_email(env.email("missing"))
        assert (await repo.update_full_name(user.id, "Tên mới")).full_name == "Tên mới"

    run_integration(scenario)


def test_vehicles_belong_to_their_owner_in_postgres(run_integration):
    async def scenario(env):
        users = PostgresAccountRepository(env.pool)
        repo = PostgresVehicleRepository(env.pool)
        owner = await users.add_user(env.email(), "hash", "An", "user")
        stranger = await users.add_user(env.email("b"), "hash", "Lạ", "user")
        vehicle = await repo.add(owner.id, ConnectorType.GBT, 60.0)
        assert [v.id for v in await repo.list_for_user(owner.id)] == [vehicle.id]
        assert (await repo.get(owner.id, vehicle.id)).connector_type is ConnectorType.GBT
        with pytest.raises(VehicleNotFoundError):
            await repo.get(stranger.id, vehicle.id)

    run_integration(scenario)


def test_session_get_returns_the_stored_session_with_the_first_stop(run_integration):
    async def scenario(env):
        repo = PostgresSessionRepository(env.pool)
        charge_point_id = await env.add_charge_point()
        start, end = datetime(2026, 12, 22, 8, tzinfo=UTC), datetime(2026, 12, 22, 9, tzinfo=UTC)
        transaction_id = await repo.start(NewSession(charge_point_id, 1, "U1", 100, start))
        assert (await repo.get(charge_point_id, transaction_id)).meter_stop is None
        await repo.stop(SessionStop(charge_point_id, transaction_id, 5_100, end, "Local"))
        await repo.stop(SessionStop(charge_point_id, transaction_id, 9_999, end, "Other"))  # gửi lại: giữ lần đầu
        stored = await repo.get(charge_point_id, transaction_id)
        assert (stored.id_tag, stored.energy_wh, stored.stop_reason, stored.stopped_at) == ("U1", 5_000, "Local", end)
        with pytest.raises(UnknownTransactionError):
            await repo.get(charge_point_id, transaction_id + 1000)
        with pytest.raises(UnknownTransactionError):
            await repo.get(await env.add_charge_point("2"), transaction_id)  # của trụ khác

    run_integration(scenario)


def test_session_start_stop_keeps_first_stop_and_stores_meter_samples(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point()
        repo = PostgresSessionRepository(env.pool)
        transaction_id = await repo.start(NewSession(cp, 1, "TAG1", 0, NOW))
        stop = SessionStop(cp, transaction_id, 1500, NOW + timedelta(hours=1), "Local")
        assert await repo.stop(stop) is True
        assert await repo.stop(SessionStop(cp, transaction_id, 9999, NOW + timedelta(hours=2), "Other")) is True
        row = await env.pool.fetchrow(
            "SELECT meter_stop, stop_reason FROM charging_sessions WHERE transaction_id = $1", transaction_id
        )
        assert (row["meter_stop"], row["stop_reason"]) == (1500, "Local")  # lần dừng đầu được giữ
        assert await repo.stop(SessionStop(cp, 10**9, 1, NOW, "Local")) is False  # mã giao dịch không có
        assert await repo.stop(SessionStop("khac-" + cp, transaction_id, 1, NOW, "Local")) is False  # sai trụ
        await repo.add_samples(cp, 1, transaction_id, [MeterSample(NOW, "Energy.Active.Import.Register", 1500.0, "Wh")])
        assert await env.pool.fetchval("SELECT count(*) FROM meter_values WHERE charge_point_id = $1", cp) == 1

    run_integration(scenario)


def test_schema_can_be_applied_repeatedly(run_integration):
    from app.db import SCHEMA

    async def scenario(env):
        await env.pool.execute(SCHEMA)
        await env.pool.execute(SCHEMA)

    run_integration(scenario)
