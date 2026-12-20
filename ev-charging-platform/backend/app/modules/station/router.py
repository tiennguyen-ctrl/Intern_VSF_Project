from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user
from app.dependencies import get_account_service, get_station_search
from app.modules.account.errors import VehicleNotFoundError
from app.modules.account.models import User
from app.modules.account.service import AccountService
from app.modules.device.models import ConnectorType
from app.modules.station.models import SearchCriteria, SearchResult
from app.modules.station.service import StationSearch

router = APIRouter(prefix="/stations", tags=["station"])


def _view(result: SearchResult) -> dict:
    port = result.port
    return {
        "charge_point_id": port.charge_point_id,
        "connector_id": port.connector_id,
        "connector_type": port.connector_type,
        "max_power_kw": port.max_power_kw,
        "charging_power_kw": result.charging_power_kw,
        "latitude": port.latitude,
        "longitude": port.longitude,
        "distance_km": round(result.distance_km, 3),
    }


@router.get("/search")
async def search_free_ports(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    radius_km: float = Query(default=5.0, gt=0, le=200),
    vehicle_id: int | None = None,
    connector_type: ConnectorType | None = None,
    min_power_kw: float | None = Query(default=None, gt=0),
    user: User = Depends(get_current_user),
    accounts: AccountService = Depends(get_account_service),
    search: StationSearch = Depends(get_station_search),
):
    """Tìm đầu sạc rảnh gần vị trí; nếu có vehicle_id thì lọc theo đầu sạc của xe đó."""
    if vehicle_id is not None:
        try:
            vehicle = await accounts.get_vehicle(user.id, vehicle_id)
        except VehicleNotFoundError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy xe")
        connector_type, vehicle_power = vehicle.connector_type, vehicle.max_power_kw
    else:
        vehicle_power = None
    criteria = SearchCriteria(latitude, longitude, radius_km, connector_type, min_power_kw, vehicle_power)
    return [_view(r) for r in await search.find_free_ports(criteria)]
