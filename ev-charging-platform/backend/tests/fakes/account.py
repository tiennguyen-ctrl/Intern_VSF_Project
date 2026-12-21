import dataclasses

from app.modules.account.errors import DuplicateEmailError, UserNotFoundError, VehicleNotFoundError
from app.modules.account.models import User, Vehicle
from app.modules.device.models import ConnectorType


class InMemoryAccountRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.vehicles: dict[int, Vehicle] = {}

    async def add_user(self, email: str, password_hash: str, full_name: str, role: str) -> User:
        if any(u.email == email for u in self.users.values()):
            raise DuplicateEmailError(email)
        user_id = len(self.users) + 1
        user = User(user_id, email, full_name, role, password_hash, f"U{user_id}")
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

    async def get_user_by_id_tag(self, id_tag: str) -> User:
        for user in self.users.values():
            if user.id_tag == id_tag:
                return user
        raise UserNotFoundError(id_tag)

    async def update_full_name(self, user_id: int, full_name: str) -> User:
        user = await self.get_user(user_id)
        updated = dataclasses.replace(user, full_name=full_name)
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
