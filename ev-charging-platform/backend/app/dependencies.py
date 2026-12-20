from fastapi import Depends
from starlette.requests import HTTPConnection

from app.config import settings
from app.modules.account.repository import PostgresAccountRepository
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer
from app.modules.device.repository import PostgresChargePointRepository
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote import RemoteCommands
from app.modules.ocpp.services import OcppServices
from app.modules.session.repository import PostgresSessionRepository
from app.modules.session.service import SessionService
from app.modules.station.repository import PostgresStationRepository
from app.modules.station.service import StationSearch


def get_device_service(connection: HTTPConnection) -> DeviceService:
    return DeviceService(PostgresChargePointRepository(connection.app.state.pool))


def get_ocpp_services(connection: HTTPConnection) -> OcppServices:
    pool = connection.app.state.pool
    return OcppServices(
        device=DeviceService(PostgresChargePointRepository(pool)),
        session=SessionService(PostgresSessionRepository(pool)),
    )


def build_account_service(pool) -> AccountService:
    tokens = TokenIssuer(settings.jwt_secret, settings.jwt_expire_minutes)
    return AccountService(PostgresAccountRepository(pool), tokens)


def get_account_service(connection: HTTPConnection) -> AccountService:
    return build_account_service(connection.app.state.pool)


def get_station_search(connection: HTTPConnection) -> StationSearch:
    return StationSearch(PostgresStationRepository(connection.app.state.pool))


def get_connections(connection: HTTPConnection) -> ConnectionRegistry:
    return connection.app.state.connections


def get_remote_commands(connection: HTTPConnection) -> RemoteCommands:
    return RemoteCommands(connection.app.state.connections, settings.remote_command_timeout_seconds)


DeviceServiceDep = Depends(get_device_service)
OcppServicesDep = Depends(get_ocpp_services)
ConnectionsDep = Depends(get_connections)
