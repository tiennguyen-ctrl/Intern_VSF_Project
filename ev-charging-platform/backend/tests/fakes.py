from datetime import datetime

from app.modules.account.errors import DuplicateEmailError, UserNotFoundError, VehicleNotFoundError
from app.modules.account.models import User, Vehicle
from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError
from app.modules.device.models import ConnectorType
from app.modules.station.models import FreePort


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


class InMemoryAccountRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.vehicles: dict[int, Vehicle] = {}

    async def add_user(self, email: str, password_hash: str, full_name: str, role: str) -> User:
        if any(u.email == email for u in self.users.values()):
            raise DuplicateEmailError(email)
        user = User(len(self.users) + 1, email, full_name, role, password_hash)
        self.users[user.id] = user
        return user

    async def get_user(self, user_id: int) -> User:
        try:
            return self.users[user_id]
        except KeyError as error:
            raise UserNotFoundError(user_id) from error

    async def get_user_by_email(self, email: str) -> User:
        for user in self.users.values():
            if user.email == email:
                return user
        raise UserNotFoundError(email)

    async def update_full_name(self, user_id: int, full_name: str) -> User:
        user = await self.get_user(user_id)
        updated = User(user.id, user.email, full_name, user.role, user.password_hash)
        self.users[user_id] = updated
        return updated

    async def add_vehicle(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        vehicle = Vehicle(len(self.vehicles) + 1, user_id, connector_type, max_power_kw)
        self.vehicles[vehicle.id] = vehicle
        return vehicle

    async def list_vehicles(self, user_id: int) -> list[Vehicle]:
        return [v for v in self.vehicles.values() if v.user_id == user_id]

    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle:
        vehicle = self.vehicles.get(vehicle_id)
        if vehicle is None or vehicle.user_id != user_id:
            raise VehicleNotFoundError(vehicle_id)
        return vehicle


class InMemoryStationRepository:
    def __init__(self, ports: list[FreePort] | None = None) -> None:
        self.ports = ports or []

    async def list_free_ports(self) -> list[FreePort]:
        return self.ports
