class InMemorySessionRepository:
    def __init__(self) -> None:
        self.sessions: dict[int, dict] = {}
        self.samples: list[tuple] = []

    async def start(self, session) -> int:
        transaction_id = len(self.sessions) + 1
        self.sessions[transaction_id] = {
            "charge_point_id": session.charge_point_id, "meter_start": session.meter_start,
            "meter_stop": None, "reason": None,
        }
        return transaction_id

    async def stop(self, stop) -> bool:
        session = self.sessions.get(stop.transaction_id)
        if session is None or session["charge_point_id"] != stop.charge_point_id:
            return False
        if session["meter_stop"] is None:
            session["meter_stop"], session["reason"] = stop.meter_stop, stop.reason
        return True

    async def add_samples(self, charge_point_id, connector_id, transaction_id, samples) -> None:
        self.samples.extend((charge_point_id, connector_id, transaction_id, s) for s in samples)
