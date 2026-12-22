from app.modules.session.errors import UnknownTransactionError
from app.modules.session.models import ChargingSession


class InMemorySessionRepository:
    def __init__(self) -> None:
        self.sessions: dict[int, dict] = {}
        self.samples: list[tuple] = []

    async def start(self, session) -> int:
        transaction_id = len(self.sessions) + 1
        self.sessions[transaction_id] = {
            "charge_point_id": session.charge_point_id, "connector_id": session.connector_id,
            "id_tag": session.id_tag, "meter_start": session.meter_start, "started_at": session.started_at,
            "meter_stop": None, "stopped_at": None, "reason": None,
        }
        return transaction_id

    async def stop(self, stop) -> bool:
        session = self.sessions.get(stop.transaction_id)
        if session is None or session["charge_point_id"] != stop.charge_point_id:
            return False
        if session["meter_stop"] is None:
            session["meter_stop"], session["stopped_at"], session["reason"] = (
                stop.meter_stop, stop.stopped_at, stop.reason)
        return True

    async def get(self, charge_point_id: str, transaction_id: int) -> ChargingSession:
        session = self.sessions.get(transaction_id)
        if session is None or session["charge_point_id"] != charge_point_id:
            raise UnknownTransactionError(transaction_id)
        return ChargingSession(
            transaction_id, session["charge_point_id"], session["connector_id"], session["id_tag"],
            session["meter_start"], session["started_at"], session["meter_stop"], session["stopped_at"],
            session["reason"],
        )

    async def add_samples(self, charge_point_id, connector_id, transaction_id, samples) -> None:
        self.samples.extend((charge_point_id, connector_id, transaction_id, s) for s in samples)
