from typing import Protocol

from app.modules.account.models import Vehicle
from app.modules.station.geo import distance_km
from app.modules.station.models import FreePort, SearchCriteria, SearchQuery, SearchResult
from app.modules.station.repository import StationRepository


class VehicleLookup(Protocol):
    """Phần của dịch vụ tài khoản mà tìm đầu sạc cần: tra xe của một người dùng."""

    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle: ...


class StationSearch:
    def __init__(self, repository: StationRepository, vehicles: VehicleLookup) -> None:
        self._repository = repository
        self._vehicles = vehicles

    # Có `vehicle_id` thì lọc theo đầu sạc và công suất của xe đó (xe không thuộc người dùng -> VehicleNotFoundError).
    async def find_free_ports(self, user_id: int, query: SearchQuery) -> list[SearchResult]:
        return await self._rank(await self._criteria(user_id, query))

    async def _criteria(self, user_id: int, query: SearchQuery) -> SearchCriteria:
        connector_type, vehicle_power = query.connector_type, None
        if query.vehicle_id is not None:
            vehicle = await self._vehicles.get_vehicle(user_id, query.vehicle_id)
            connector_type, vehicle_power = vehicle.connector_type, vehicle.max_power_kw
        return SearchCriteria(
            query.latitude, query.longitude, query.radius_km, connector_type, query.min_power_kw, vehicle_power
        )

    async def _rank(self, criteria: SearchCriteria) -> list[SearchResult]:
        ports = await self._repository.list_free_ports()
        results = [self._result(port, criteria) for port in ports if self._fits(port, criteria)]
        within_radius = [r for r in results if r.distance_km <= criteria.radius_km]
        return sorted(within_radius, key=lambda r: r.distance_km)

    @staticmethod
    def _fits(port: FreePort, criteria: SearchCriteria) -> bool:
        if criteria.connector_type is not None and port.connector_type != criteria.connector_type:
            return False
        return criteria.min_power_kw is None or port.max_power_kw >= criteria.min_power_kw

    @staticmethod
    def _result(port: FreePort, criteria: SearchCriteria) -> SearchResult:
        distance = distance_km(criteria.latitude, criteria.longitude, port.latitude, port.longitude)
        vehicle_limit = criteria.vehicle_max_power_kw
        power = port.max_power_kw if vehicle_limit is None else min(port.max_power_kw, vehicle_limit)
        return SearchResult(port, distance, power)
