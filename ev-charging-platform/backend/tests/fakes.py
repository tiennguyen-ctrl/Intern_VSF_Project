from datetime import datetime

from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError


class InMemoryChargePointRepository:
    def __init__(self) -> None:
        self.key_hashes: dict[str, str] = {}
        self.connection: dict[str, bool] = {}
        self.boot_info: dict[str, tuple[str, str]] = {}
        self.connectors: dict[tuple[str, int], tuple[str, str]] = {}
        self.last_seen: dict[str, datetime] = {}

    async def add(self, charge_point_id: str, auth_key_hash: str) -> None:
        if charge_point_id in self.key_hashes:
            raise DuplicateChargePointError(charge_point_id)
        self.key_hashes[charge_point_id] = auth_key_hash

    async def get_auth_key_hash(self, charge_point_id: str) -> str:
        try:
            return self.key_hashes[charge_point_id]
        except KeyError as error:
            raise ChargePointNotFoundError(charge_point_id) from error

    async def set_connection(self, charge_point_id: str, online: bool, at: datetime) -> None:
        self.connection[charge_point_id] = online
        self.last_seen[charge_point_id] = at

    async def set_all_offline(self) -> None:
        self.connection = {cp: False for cp in self.connection}

    async def touch(self, charge_point_id: str, at: datetime) -> None:
        self.last_seen[charge_point_id] = at

    async def save_boot_info(self, charge_point_id: str, vendor: str, model: str) -> None:
        self.boot_info[charge_point_id] = (vendor, model)

    async def save_connector_status(self, connector) -> None:
        self.connectors[(connector.charge_point_id, connector.connector_id)] = (connector.status, connector.error_code)

    async def list_all(self) -> list[dict]:
        return [{"id": cp, "connection": "online" if on else "offline"} for cp, on in self.connection.items()]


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
