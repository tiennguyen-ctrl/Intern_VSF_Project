from app.modules.station.geo import distance_km
from app.modules.station.models import FreePort, SearchCriteria, SearchResult
from app.modules.station.repository import StationRepository


class StationSearch:
    def __init__(self, repository: StationRepository) -> None:
        self._repository = repository

    async def find_free_ports(self, criteria: SearchCriteria) -> list[SearchResult]:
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
