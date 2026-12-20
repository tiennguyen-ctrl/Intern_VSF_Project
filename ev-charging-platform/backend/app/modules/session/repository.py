from typing import Protocol

import asyncpg

from app.modules.session.models import MeterSample, NewSession, SessionStop


class SessionRepository(Protocol):
    async def start(self, session: NewSession) -> int: ...
    async def stop(self, stop: SessionStop) -> bool: ...
    async def add_samples(
        self, charge_point_id: str, connector_id: int, transaction_id: int | None, samples: list[MeterSample]
    ) -> None: ...


class PostgresSessionRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def start(self, session: NewSession) -> int:
        return await self._pool.fetchval(
            """
            INSERT INTO charging_sessions (charge_point_id, connector_id, id_tag, meter_start, started_at)
            VALUES ($1, $2, $3, $4, $5) RETURNING transaction_id
            """,
            session.charge_point_id, session.connector_id, session.id_tag,
            session.meter_start, session.started_at,
        )

    async def stop(self, stop: SessionStop) -> bool:
        # COALESCE giữ giá trị của lần dừng đầu tiên nếu trụ gửi lại StopTransaction.
        updated = await self._pool.fetchval(
            """
            UPDATE charging_sessions
            SET meter_stop = COALESCE(meter_stop, $3),
                stopped_at = COALESCE(stopped_at, $4),
                stop_reason = COALESCE(stop_reason, $5)
            WHERE transaction_id = $1 AND charge_point_id = $2
            RETURNING transaction_id
            """,
            stop.transaction_id, stop.charge_point_id, stop.meter_stop, stop.stopped_at, stop.reason,
        )
        return updated is not None

    async def add_samples(
        self, charge_point_id: str, connector_id: int, transaction_id: int | None, samples: list[MeterSample]
    ) -> None:
        await self._pool.executemany(
            """
            INSERT INTO meter_values (time, charge_point_id, connector_id, transaction_id, measurand, value, unit)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            [(s.time, charge_point_id, connector_id, transaction_id, s.measurand, s.value, s.unit) for s in samples],
        )
