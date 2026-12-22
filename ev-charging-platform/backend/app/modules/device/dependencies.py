import asyncpg
from starlette.requests import HTTPConnection

from app.modules.device.repository import PostgresChargePointRepository
from app.modules.device.service import DeviceService


def build_device_service(pool: asyncpg.Pool) -> DeviceService:
    return DeviceService(PostgresChargePointRepository(pool))


def get_device_service(connection: HTTPConnection) -> DeviceService:
    return build_device_service(connection.app.state.pool)
