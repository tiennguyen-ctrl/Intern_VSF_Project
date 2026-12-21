from datetime import timedelta
from types import SimpleNamespace

from app import dependencies
from app.config import settings
from app.modules.account.service import AccountService
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote import RemoteCommands
from app.modules.ocpp.services import OcppServices
from app.modules.reservation.locks import RedisSlotLock
from app.modules.reservation.repository import PostgresReservationRepository
from app.modules.reservation.service import ReservationService
from app.modules.station.service import StationSearch

REGISTRY = ConnectionRegistry()
STATE = SimpleNamespace(pool="POOL", redis="REDIS", connections=REGISTRY)
CONNECTION = SimpleNamespace(app=SimpleNamespace(state=STATE))


def test_each_getter_assembles_its_service_from_application_state():
    assert isinstance(dependencies.get_device_service(CONNECTION), DeviceService)
    assert isinstance(dependencies.get_account_service(CONNECTION), AccountService)
    assert isinstance(dependencies.get_station_search(CONNECTION), StationSearch)
    assert isinstance(dependencies.get_remote_commands(CONNECTION), RemoteCommands)
    assert isinstance(dependencies.get_ocpp_services(CONNECTION), OcppServices)
    assert dependencies.get_connections(CONNECTION) is REGISTRY


def test_reservation_service_gets_the_pool_and_the_redis_client():
    service = dependencies.get_reservation_service(CONNECTION)
    assert isinstance(service, ReservationService)
    assert isinstance(service._repository, PostgresReservationRepository)
    assert isinstance(service._slot_lock, RedisSlotLock)
    assert service._policy == dependencies.build_reservation_policy()


def test_policy_comes_from_settings():
    policy = dependencies.build_reservation_policy()
    assert policy.no_show_grace == timedelta(minutes=settings.reservation_grace_minutes)
    assert policy.max_duration == timedelta(hours=settings.reservation_max_duration_hours)
    assert policy.max_advance == timedelta(days=settings.reservation_max_advance_days)
    assert policy.max_active == settings.reservation_max_active
