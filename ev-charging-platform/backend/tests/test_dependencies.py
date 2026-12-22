from datetime import timedelta
from types import SimpleNamespace

from app import dependencies
from app.modules.account import dependencies as account_deps
from app.modules.device import dependencies as device_deps
from app.modules.ledger.repository import PostgresLedgerRepository
from app.modules.payment import dependencies as payment_deps
from app.modules.payment.billing import ChargeBiller
from app.modules.payment.penalty import PenaltyCharger
from app.modules.payment.provider import VietQrProvider
from app.modules.payment.repository import PostgresPaymentOrderRepository
from app.modules.payment.service import PaymentService
from app.modules.reservation import dependencies as reservation_deps
from app.modules.vehicle import dependencies as vehicle_deps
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
from app.modules.vehicle.service import VehicleService

REGISTRY = ConnectionRegistry()
STATE = SimpleNamespace(pool="POOL", redis="REDIS", connections=REGISTRY)
CONNECTION = SimpleNamespace(app=SimpleNamespace(state=STATE))


def test_each_getter_assembles_its_service_from_application_state():
    assert isinstance(device_deps.get_device_service(CONNECTION), DeviceService)
    assert isinstance(account_deps.get_account_service(CONNECTION), AccountService)
    assert isinstance(vehicle_deps.get_vehicle_service(CONNECTION), VehicleService)
    assert isinstance(dependencies.get_station_search(CONNECTION), StationSearch)
    assert isinstance(dependencies.get_remote_commands(CONNECTION), RemoteCommands)
    assert isinstance(dependencies.get_ocpp_services(CONNECTION), OcppServices)
    assert dependencies.get_connections(CONNECTION) is REGISTRY


def test_reservation_service_gets_the_pool_and_the_redis_client():
    service = dependencies.get_reservation_service(CONNECTION)
    assert isinstance(service, ReservationService)
    assert isinstance(service._repository, PostgresReservationRepository)
    assert isinstance(service._slot_lock, RedisSlotLock)
    assert service._policy == reservation_deps.build_reservation_policy()


def test_reservation_service_is_wired_to_payment_for_penalties_and_debts():
    service = dependencies.get_reservation_service(CONNECTION)
    (charger,) = service._events._listeners
    assert isinstance(charger, PenaltyCharger) and charger._policy == payment_deps.build_penalty_policy()
    assert isinstance(service._debts, PaymentService)


def test_session_service_is_wired_to_billing_with_the_configured_tariff():
    service = dependencies.build_session_service("POOL")
    (biller,) = service._events._listeners
    assert isinstance(biller, ChargeBiller)
    assert biller._tariff == payment_deps.build_tariff_policy()
    assert isinstance(biller._orders, PaymentService)


def test_penalty_policy_comes_from_settings():
    policy = payment_deps.build_penalty_policy()
    assert policy.late_cancel_fee == settings.penalty_late_cancel_vnd
    assert policy.no_show_fee == settings.penalty_no_show_vnd


def test_tariff_policy_comes_from_settings():
    assert payment_deps.build_tariff_policy().price_per_kwh == settings.tariff_vnd_per_kwh


def test_policy_comes_from_settings():
    policy = reservation_deps.build_reservation_policy()
    assert policy.no_show_grace == timedelta(minutes=settings.reservation_grace_minutes)
    assert policy.max_duration == timedelta(hours=settings.reservation_max_duration_hours)
    assert policy.max_advance == timedelta(days=settings.reservation_max_advance_days)
    assert policy.max_active == settings.reservation_max_active
    assert policy.late_cancel_window == timedelta(minutes=settings.reservation_late_cancel_minutes)


def test_payment_service_gets_the_pool_the_ledger_and_the_configured_bank_account():
    service = payment_deps.get_payment_service(CONNECTION)
    assert isinstance(service, PaymentService)
    assert isinstance(service._orders, PostgresPaymentOrderRepository)
    assert isinstance(service._ledger, PostgresLedgerRepository)
    assert isinstance(service._provider, VietQrProvider)
    assert service._order_lifetime == timedelta(minutes=settings.payment_order_lifetime_minutes)


def test_payment_provider_uses_the_account_from_settings():
    account = payment_deps.build_payment_provider()._account
    assert (account.bank_id, account.account_number) == (settings.payment_bank_id, settings.payment_account_number)
