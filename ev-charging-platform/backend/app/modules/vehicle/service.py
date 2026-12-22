from app.modules.device.models import ConnectorType
from app.modules.vehicle.models import Vehicle
from app.modules.vehicle.repository import VehicleRepository


class VehicleService:
    def __init__(self, repository: VehicleRepository) -> None:
        self._repository = repository

    async def add_vehicle(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        return await self._repository.add(user_id, connector_type, max_power_kw)

    async def list_vehicles(self, user_id: int) -> list[Vehicle]:
        return await self._repository.list_for_user(user_id)

    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle:
        """Xe của đúng người dùng này; xe người khác hay không tồn tại đều ném VehicleNotFoundError."""
        return await self._repository.get(user_id, vehicle_id)
