from datetime import timedelta

import asyncpg
from redis.asyncio import Redis
from starlette.requests import HTTPConnection

from app.config import settings
from app.modules.account.repository import PostgresAccountRepository
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer
from app.modules.device.repository import PostgresChargePointRepository
from app.modules.device.service import DeviceService
from app.modules.ocpp.authorization import StartAuthorizer
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote import RemoteCommands
from app.modules.ocpp.services import OcppServices
from app.modules.reservation.locks import RedisSlotLock
from app.modules.reservation.policy import ReservationPolicy
from app.modules.reservation.repository import PostgresReservationRepository
from app.modules.reservation.service import ReservationService
from app.modules.session.repository import PostgresSessionRepository
from app.modules.session.service import SessionService
from app.modules.station.repository import PostgresStationRepository
from app.modules.station.service import StationSearch


def build_device_service(pool: asyncpg.Pool) -> DeviceService:
    return DeviceService(PostgresChargePointRepository(pool))


def build_account_service(pool: asyncpg.Pool) -> AccountService:
    tokens = TokenIssuer(settings.jwt_secret, settings.jwt_expire_minutes)
    return AccountService(PostgresAccountRepository(pool), tokens)


def build_reservation_policy() -> ReservationPolicy:
    return ReservationPolicy(
        max_duration=timedelta(hours=settings.reservation_max_duration_hours),
        max_advance=timedelta(days=settings.reservation_max_advance_days),
        max_active=settings.reservation_max_active,
        no_show_grace=timedelta(minutes=settings.reservation_grace_minutes),
    )


def build_reservation_service(pool: asyncpg.Pool, redis: Redis) -> ReservationService:
    return ReservationService(
        PostgresReservationRepository(pool), RedisSlotLock(redis), build_reservation_policy()
    )


def get_device_service(connection: HTTPConnection) -> DeviceService:
    return build_device_service(connection.app.state.pool)


def get_ocpp_services(connection: HTTPConnection) -> OcppServices:
    pool, redis = connection.app.state.pool, connection.app.state.redis
    return OcppServices(
        device=build_device_service(pool),
        session=SessionService(PostgresSessionRepository(pool)),
        authorizer=StartAuthorizer(build_account_service(pool), build_reservation_service(pool, redis)),
        heartbeat_interval_seconds=settings.heartbeat_interval_seconds,
    )


def get_account_service(connection: HTTPConnection) -> AccountService:
    return build_account_service(connection.app.state.pool)


def get_station_search(connection: HTTPConnection) -> StationSearch:
    pool = connection.app.state.pool
    return StationSearch(PostgresStationRepository(pool), build_account_service(pool))


def get_reservation_service(connection: HTTPConnection) -> ReservationService:
    state = connection.app.state
    return build_reservation_service(state.pool, state.redis)


def get_connections(connection: HTTPConnection) -> ConnectionRegistry:
    return connection.app.state.connections


def get_remote_commands(connection: HTTPConnection) -> RemoteCommands:
    return RemoteCommands(connection.app.state.connections, settings.remote_command_timeout_seconds)

