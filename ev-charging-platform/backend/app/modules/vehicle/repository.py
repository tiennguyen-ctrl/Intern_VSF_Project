from typing import Protocol

import asyncpg

from app.modules.device.models import ConnectorType
from app.modules.vehicle.errors import VehicleNotFoundError
from app.modules.vehicle.models import Vehicle


class VehicleRepository(Protocol):
    async def add(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle: ...
    async def list_for_user(self, user_id: int) -> list[Vehicle]: ...
    async def get(self, user_id: int, vehicle_id: int) -> Vehicle: ...


def _vehicle(row: asyncpg.Record) -> Vehicle:
    return Vehicle(row["id"], row["user_id"], ConnectorType(row["connector_type"]), row["max_power_kw"])


class PostgresVehicleRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def add(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        row = await self._pool.fetchrow(
            "INSERT INTO vehicles (user_id, connector_type, max_power_kw) VALUES ($1, $2, $3) RETURNING *",
            user_id, connector_type.value, max_power_kw,
        )
        return _vehicle(row)

    async def list_for_user(self, user_id: int) -> list[Vehicle]:
        rows = await self._pool.fetch("SELECT * FROM vehicles WHERE user_id = $1 ORDER BY id", user_id)
        return [_vehicle(row) for row in rows]

    async def get(self, user_id: int, vehicle_id: int) -> Vehicle:
        row = await self._pool.fetchrow(
            "SELECT * FROM vehicles WHERE id = $1 AND user_id = $2", vehicle_id, user_id
        )
        if row is None:
            raise VehicleNotFoundError(vehicle_id)
        return _vehicle(row)
