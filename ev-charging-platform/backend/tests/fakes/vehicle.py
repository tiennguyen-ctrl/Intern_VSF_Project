from app.modules.device.models import ConnectorType
from app.modules.vehicle.errors import VehicleNotFoundError
from app.modules.vehicle.models import Vehicle


class InMemoryVehicleRepository:
    def __init__(self) -> None:
        self.vehicles: dict[int, Vehicle] = {}

    async def add(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        vehicle = Vehicle(len(self.vehicles) + 1, user_id, connector_type, max_power_kw)
        self.vehicles[vehicle.id] = vehicle
        return vehicle

    async def list_for_user(self, user_id: int) -> list[Vehicle]:
        return [v for v in self.vehicles.values() if v.user_id == user_id]

    async def get(self, user_id: int, vehicle_id: int) -> Vehicle:
        vehicle = self.vehicles.get(vehicle_id)
        if vehicle is None or vehicle.user_id != user_id:
            raise VehicleNotFoundError(vehicle_id)
        return vehicle
