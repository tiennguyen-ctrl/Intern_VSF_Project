from collections.abc import Sequence

from app.modules.session.errors import UnknownTransactionError
from app.modules.session.listeners import SessionEvents, SessionListener
from app.modules.session.models import MeterSample, NewSession, SessionStop
from app.modules.session.repository import SessionRepository


class SessionService:
    def __init__(self, repository: SessionRepository, *, listeners: Sequence[SessionListener] = ()) -> None:
        self._repository = repository
        self._events = SessionEvents(listeners)

    async def start(self, session: NewSession) -> int:
        return await self._repository.start(session)

    async def stop(self, stop: SessionStop) -> None:
        if not await self._repository.stop(stop):
            raise UnknownTransactionError(stop.transaction_id)
        # Báo cả khi trụ gửi lại StopTransaction: người nghe phải chịu được sự kiện lặp, và nhờ vậy lần gửi lại
        # còn sửa được việc lần trước người nghe bị lỗi. Phiên đọc lại từ kho nên luôn là số đo của lần dừng đầu.
        await self._events.stopped(await self._repository.get(stop.charge_point_id, stop.transaction_id))

    async def record_meter_values(
        self, charge_point_id: str, connector_id: int, transaction_id: int | None, samples: list[MeterSample]
    ) -> None:
        await self._repository.add_samples(charge_point_id, connector_id, transaction_id, samples)
