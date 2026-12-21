from datetime import datetime, UTC

from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError
from app.modules.device.models import ChargePoint, ConnectionState

REGISTERED_AT = datetime(2026, 12, 20, tzinfo=UTC)


class InMemoryChargePointRepository:
    def __init__(self) -> None:
        self.key_hashes: dict[str, str] = {}
        self.connection: dict[str, bool] = {}
        self.boot_info: dict[str, tuple[str, str]] = {}
        self.connectors: dict[tuple[str, int], tuple[str, str]] = {}
        self.last_seen: dict[str, datetime] = {}
        self.registered: dict[str, object] = {}

    async def add(self, charge_point) -> None:
        if charge_point.id in self.key_hashes:
            raise DuplicateChargePointError(charge_point.id)
        self.key_hashes[charge_point.id] = charge_point.auth_key_hash
        self.registered[charge_point.id] = charge_point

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

    async def list_all(self) -> list[ChargePoint]:
        return [self._charge_point(registered) for registered in self.registered.values()]

    def _charge_point(self, registered) -> ChargePoint:
        online = self.connection.get(registered.id, False)
        vendor, model = self.boot_info.get(registered.id, (None, None))
        return ChargePoint(
            registered.id, vendor, model, ConnectionState.ONLINE if online else ConnectionState.OFFLINE,
            registered.latitude, registered.longitude, self.last_seen.get(registered.id), REGISTERED_AT,
        )
