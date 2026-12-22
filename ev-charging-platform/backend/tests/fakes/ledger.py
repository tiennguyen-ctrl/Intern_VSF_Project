from datetime import UTC, datetime

from app.modules.ledger.errors import IdempotencyKeyReusedError
from app.modules.ledger.models import NewTransfer, Transfer


class InMemoryLedgerRepository:
    def __init__(self) -> None:
        self.transfers: dict[str, Transfer] = {}

    async def transfer(self, request: NewTransfer) -> Transfer:
        existing = self.transfers.get(request.idempotency_key)
        if existing is not None:
            if not existing.matches(request):
                raise IdempotencyKeyReusedError(request.idempotency_key)
            return existing
        created = Transfer(
            len(self.transfers) + 1, request.kind, request.idempotency_key, request.source, request.target,
            request.amount, datetime.now(UTC),
        )
        self.transfers[request.idempotency_key] = created
        return created
