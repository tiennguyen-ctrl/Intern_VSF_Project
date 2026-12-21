from itertools import groupby
from typing import Protocol

import asyncpg

from app.modules.ledger.errors import IdempotencyKeyReusedError
from app.modules.ledger.models import Account, NewTransfer, Transfer, TransferKind


class LedgerRepository(Protocol):
    async def transfer(self, request: NewTransfer) -> Transfer: ...


def _group_into_transfers(rows: list[asyncpg.Record]) -> list[Transfer]:
    """Ghép các dòng sổ cái (mỗi lần ghi hai dòng) lại thành `Transfer`, mới nhất trước."""
    ordered = sorted(rows, key=lambda row: row["id"], reverse=True)
    return [_build_transfer(list(entries)) for _, entries in groupby(ordered, key=lambda row: row["id"])]


def _build_transfer(entries: list[asyncpg.Record]) -> Transfer:
    first = entries[0]
    outgoing = next(entry for entry in entries if entry["entry_amount"] < 0)
    incoming = next(entry for entry in entries if entry["entry_amount"] > 0)
    return Transfer(
        first["id"], TransferKind(first["kind"]), first["idempotency_key"],
        Account(outgoing["account"]), Account(incoming["account"]), first["amount_vnd"], first["created_at"],
    )


_SELECT_TRANSFERS = (
    "SELECT t.id, t.kind, t.idempotency_key, t.amount_vnd, t.created_at, "
    "e.account, e.amount_vnd AS entry_amount "
    "FROM ledger_transfers t JOIN ledger_entries e ON e.transfer_id = t.id "
)


class PostgresLedgerRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    # Ghi một khoản vào sổ cái trong một giao dịch cơ sở dữ liệu: bản ghi chính và hai dòng đối ứng.
    # Gửi lại cùng khóa chống trùng -> trả lại bản ghi cũ, không ghi thêm;
    # nhưng cùng khóa mà nội dung khác -> IdempotencyKeyReusedError.
    async def transfer(self, request: NewTransfer) -> Transfer:
        async with self._pool.acquire() as connection, connection.transaction():
            transfer_id = await connection.fetchval(
                "INSERT INTO ledger_transfers (kind, idempotency_key, amount_vnd) VALUES ($1, $2, $3) "
                "ON CONFLICT (idempotency_key) DO NOTHING RETURNING id",
                request.kind.value, request.idempotency_key, request.amount,
            )
            if transfer_id is None:
                return await self._replay(connection, request)
            await self._post(connection, transfer_id, request.source, -request.amount)
            await self._post(connection, transfer_id, request.target, request.amount)
            rows = await connection.fetch(_SELECT_TRANSFERS + "WHERE t.id = $1", transfer_id)
            return _group_into_transfers(rows)[0]

    async def _post(self, connection: asyncpg.Connection, transfer_id: int, account: Account, delta: int) -> None:
        await connection.execute(
            "INSERT INTO ledger_entries (transfer_id, account, amount_vnd) VALUES ($1, $2, $3)",
            transfer_id, account.name, delta,
        )

    async def _replay(self, connection: asyncpg.Connection, request: NewTransfer) -> Transfer:
        rows = await connection.fetch(_SELECT_TRANSFERS + "WHERE t.idempotency_key = $1", request.idempotency_key)
        existing = _group_into_transfers(rows)[0]
        if not existing.matches(request):
            raise IdempotencyKeyReusedError(request.idempotency_key)
        return existing
