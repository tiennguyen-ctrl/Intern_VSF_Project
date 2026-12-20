from app.modules.session.errors import UnknownTransactionError
from app.modules.session.models import MeterSample, NewSession, SessionStop
from app.modules.session.repository import SessionRepository


class SessionService:
    def __init__(self, repository: SessionRepository) -> None:
        self._repository = repository

    async def start(self, session: NewSession) -> int:
        return await self._repository.start(session)

    async def stop(self, stop: SessionStop) -> None:
        if not await self._repository.stop(stop):
            raise UnknownTransactionError(stop.transaction_id)

    async def record_meter_values(
        self, charge_point_id: str, connector_id: int, transaction_id: int | None, samples: list[MeterSample]
    ) -> None:
        await self._repository.add_samples(charge_point_id, connector_id, transaction_id, samples)
