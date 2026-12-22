import asyncpg
from starlette.requests import HTTPConnection

from app.modules.vehicle.repository import PostgresVehicleRepository
from app.modules.vehicle.service import VehicleService


def build_vehicle_service(pool: asyncpg.Pool) -> VehicleService:
    return VehicleService(PostgresVehicleRepository(pool))


def get_vehicle_service(connection: HTTPConnection) -> VehicleService:
    return build_vehicle_service(connection.app.state.pool)
