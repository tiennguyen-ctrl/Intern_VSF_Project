from typing import Protocol

import asyncpg

from app.modules.device.models import ConnectionState, ConnectorState, ConnectorType
from app.modules.station.models import FreePort


class StationRepository(Protocol):
    async def list_free_ports(self) -> list[FreePort]: ...


class PostgresStationRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def list_free_ports(self) -> list[FreePort]:
        """Đầu sạc rảnh của các trụ đang online và đã có vị trí."""
        rows = await self._pool.fetch(
            """
            SELECT cp.id, cp.latitude, cp.longitude, c.connector_id, c.connector_type, c.max_power_kw
            FROM charge_points cp
            JOIN connectors c ON c.charge_point_id = cp.id
            WHERE cp.connection = $1 AND c.status = $2
              AND cp.latitude IS NOT NULL AND cp.longitude IS NOT NULL
              AND c.connector_type IS NOT NULL AND c.max_power_kw IS NOT NULL
            """,
            ConnectionState.ONLINE.value, ConnectorState.AVAILABLE.value,
        )
        return [
            FreePort(r["id"], r["latitude"], r["longitude"], r["connector_id"],
                     ConnectorType(r["connector_type"]), r["max_power_kw"])
            for r in rows
        ]
