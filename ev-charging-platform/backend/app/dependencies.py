"""Chỗ duy nhất ghép nhiều module với nhau; phần ghép riêng của từng module nằm trong dependencies.py của module đó."""
import asyncpg
from redis.asyncio import Redis
from starlette.requests import HTTPConnection

from app.config import settings
from app.modules.account.dependencies import build_account_service
from app.modules.device.dependencies import build_device_service
from app.modules.ocpp.authorization import StartAuthorizer
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote import RemoteCommands
from app.modules.ocpp.services import OcppServices
from app.modules.payment.billing import ChargeBiller
from app.modules.payment.dependencies import build_payment_service, build_penalty_policy, build_tariff_policy
from app.modules.payment.penalty import PenaltyCharger
from app.modules.reservation.dependencies import build_reservation_policy
from app.modules.reservation.locks import RedisSlotLock
from app.modules.reservation.repository import PostgresReservationRepository
from app.modules.reservation.service import ReservationService
from app.modules.session.repository import PostgresSessionRepository
from app.modules.session.service import SessionService
from app.modules.station.repository import PostgresStationRepository
from app.modules.station.service import StationSearch
from app.modules.vehicle.dependencies import build_vehicle_service


def build_reservation_service(pool: asyncpg.Pool, redis: Redis) -> ReservationService:
    """Giữ chỗ nối với thanh toán: hủy muộn hoặc no-show thì phạt, còn nợ phạt thì không đặt chỗ mới."""
    payments = build_payment_service(pool)
    return ReservationService(
        PostgresReservationRepository(pool),
        RedisSlotLock(redis),
        build_reservation_policy(),
        listeners=[PenaltyCharger(payments, build_penalty_policy())],
        debts=payments,
    )


def build_session_service(pool: asyncpg.Pool) -> SessionService:
    """Phiên sạc nối với thanh toán: phiên dừng thì tạo đơn phí sạc cho chủ của idTag."""
    biller = ChargeBiller(build_account_service(pool), build_payment_service(pool), build_tariff_policy())
    return SessionService(PostgresSessionRepository(pool), listeners=[biller])


def get_reservation_service(connection: HTTPConnection) -> ReservationService:
    state = connection.app.state
    return build_reservation_service(state.pool, state.redis)


def get_ocpp_services(connection: HTTPConnection) -> OcppServices:
    pool, redis = connection.app.state.pool, connection.app.state.redis
    return OcppServices(
        device=build_device_service(pool),
        session=build_session_service(pool),
        authorizer=StartAuthorizer(build_account_service(pool), build_reservation_service(pool, redis)),
        heartbeat_interval_seconds=settings.heartbeat_interval_seconds,
    )


def get_station_search(connection: HTTPConnection) -> StationSearch:
    pool = connection.app.state.pool
    return StationSearch(PostgresStationRepository(pool), build_vehicle_service(pool))


def get_connections(connection: HTTPConnection) -> ConnectionRegistry:
    return connection.app.state.connections


def get_remote_commands(connection: HTTPConnection) -> RemoteCommands:
    return RemoteCommands(connection.app.state.connections, settings.remote_command_timeout_seconds)
