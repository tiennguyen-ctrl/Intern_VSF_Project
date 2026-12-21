from datetime import datetime
from typing import Protocol

import asyncpg

from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError
from app.modules.device.models import (
    ERROR_CODE_NONE,
    ChargePoint,
    ConnectionState,
    ConnectorState,
    ConnectorStatus,
    NewChargePoint,
)


class ChargePointRepository(Protocol):
    async def add(self, charge_point: NewChargePoint) -> None: ...
    async def get_auth_key_hash(self, charge_point_id: str) -> str: ...
    async def set_connection(self, charge_point_id: str, online: bool, at: datetime) -> None: ...
    async def set_all_offline(self) -> None: ...
    async def touch(self, charge_point_id: str, at: datetime) -> None: ...
    async def save_boot_info(self, charge_point_id: str, vendor: str, model: str) -> None: ...
    async def save_connector_status(self, connector: ConnectorStatus) -> None: ...
    async def list_all(self) -> list[ChargePoint]: ...


class PostgresChargePointRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def add(self, charge_point: NewChargePoint) -> None:
        try:
            async with self._pool.acquire() as connection, connection.transaction():
                await connection.execute(
                    "INSERT INTO charge_points (id, auth_key_hash, latitude, longitude) VALUES ($1, $2, $3, $4)",
                    charge_point.id, charge_point.auth_key_hash, charge_point.latitude, charge_point.longitude,
                )
                for spec in charge_point.connectors:
                    await connection.execute(
                        "INSERT INTO connectors "
                        "(charge_point_id, connector_id, status, error_code, connector_type, max_power_kw) "
                        "VALUES ($1, $2, $3, $4, $5, $6)",
                        charge_point.id, spec.connector_id, ConnectorState.UNAVAILABLE.value, ERROR_CODE_NONE,
                        spec.connector_type.value, spec.max_power_kw,
                    )
        except asyncpg.UniqueViolationError as error:
            raise DuplicateChargePointError(charge_point.id) from error

    async def get_auth_key_hash(self, charge_point_id: str) -> str:
        auth_key_hash = await self._pool.fetchval(
            "SELECT auth_key_hash FROM charge_points WHERE id = $1", charge_point_id
        )
        if auth_key_hash is None:
            raise ChargePointNotFoundError(charge_point_id)
        return auth_key_hash

    async def set_connection(self, charge_point_id: str, online: bool, at: datetime) -> None:
        await self._pool.execute(
            "UPDATE charge_points SET connection = $2, last_seen = $3 WHERE id = $1",
            charge_point_id, (ConnectionState.ONLINE if online else ConnectionState.OFFLINE).value, at,
        )

    async def set_all_offline(self) -> None:
        await self._pool.execute(
            "UPDATE charge_points SET connection = $1", ConnectionState.OFFLINE.value
        )

    async def touch(self, charge_point_id: str, at: datetime) -> None:
        await self._pool.execute(
            "UPDATE charge_points SET last_seen = $2 WHERE id = $1", charge_point_id, at
        )

    async def save_boot_info(self, charge_point_id: str, vendor: str, model: str) -> None:
        await self._pool.execute(
            "UPDATE charge_points SET vendor = $2, model = $3 WHERE id = $1",
            charge_point_id, vendor, model,
        )

    async def save_connector_status(self, connector: ConnectorStatus) -> None:
        await self._pool.execute(
            """
            INSERT INTO connectors (charge_point_id, connector_id, status, error_code, updated_at)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (charge_point_id, connector_id)
            DO UPDATE SET status = $3, error_code = $4, updated_at = $5
            """,
            connector.charge_point_id, connector.connector_id, connector.status,
            connector.error_code, connector.updated_at,
        )

    async def list_all(self) -> list[ChargePoint]:
        rows = await self._pool.fetch(
            "SELECT id, vendor, model, connection, latitude, longitude, last_seen, registered_at "
            "FROM charge_points ORDER BY id"
        )
        return [ChargePoint(**{**row, "connection": ConnectionState(row["connection"])}) for row in rows]
