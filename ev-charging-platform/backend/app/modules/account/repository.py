from typing import Protocol

import asyncpg

from app.modules.account.errors import DuplicateEmailError, UserNotFoundError, VehicleNotFoundError
from app.modules.account.models import User, Vehicle
from app.modules.device.models import ConnectorType


class AccountRepository(Protocol):
    async def add_user(self, email: str, password_hash: str, full_name: str, role: str) -> User: ...
    async def get_user(self, user_id: int) -> User: ...
    async def get_user_by_email(self, email: str) -> User: ...
    async def get_user_by_id_tag(self, id_tag: str) -> User: ...
    async def update_full_name(self, user_id: int, full_name: str) -> User: ...
    async def add_vehicle(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle: ...
    async def list_vehicles(self, user_id: int) -> list[Vehicle]: ...
    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle: ...


def _user(row: asyncpg.Record) -> User:
    return User(row["id"], row["email"], row["full_name"], row["role"], row["password_hash"], row["id_tag"])


def _vehicle(row: asyncpg.Record) -> Vehicle:
    return Vehicle(row["id"], row["user_id"], ConnectorType(row["connector_type"]), row["max_power_kw"])


class PostgresAccountRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def add_user(self, email: str, password_hash: str, full_name: str, role: str) -> User:
        try:
            row = await self._pool.fetchrow(
                "INSERT INTO users (email, password_hash, full_name, role) VALUES ($1, $2, $3, $4) RETURNING *",
                email, password_hash, full_name, role,
            )
        except asyncpg.UniqueViolationError as error:
            raise DuplicateEmailError(email) from error
        return _user(row)

    async def get_user(self, user_id: int) -> User:
        return self._found(await self._pool.fetchrow("SELECT * FROM users WHERE id = $1", user_id), user_id)

    async def get_user_by_email(self, email: str) -> User:
        return self._found(await self._pool.fetchrow("SELECT * FROM users WHERE email = $1", email), email)

    async def get_user_by_id_tag(self, id_tag: str) -> User:
        return self._found(await self._pool.fetchrow("SELECT * FROM users WHERE id_tag = $1", id_tag), id_tag)

    async def update_full_name(self, user_id: int, full_name: str) -> User:
        row = await self._pool.fetchrow(
            "UPDATE users SET full_name = $2 WHERE id = $1 RETURNING *", user_id, full_name
        )
        return self._found(row, user_id)

    async def add_vehicle(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        row = await self._pool.fetchrow(
            "INSERT INTO vehicles (user_id, connector_type, max_power_kw) VALUES ($1, $2, $3) RETURNING *",
            user_id, connector_type.value, max_power_kw,
        )
        return _vehicle(row)

    async def list_vehicles(self, user_id: int) -> list[Vehicle]:
        rows = await self._pool.fetch("SELECT * FROM vehicles WHERE user_id = $1 ORDER BY id", user_id)
        return [_vehicle(row) for row in rows]

    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle:
        row = await self._pool.fetchrow(
            "SELECT * FROM vehicles WHERE id = $1 AND user_id = $2", vehicle_id, user_id
        )
        if row is None:
            raise VehicleNotFoundError(vehicle_id)
        return _vehicle(row)

    @staticmethod
    def _found(row: asyncpg.Record | None, key) -> User:
        if row is None:
            raise UserNotFoundError(key)
        return _user(row)
