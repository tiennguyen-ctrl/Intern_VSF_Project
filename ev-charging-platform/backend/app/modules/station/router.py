from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.dependencies import get_station_search
from app.modules.account.models import User
from app.modules.device.models import ConnectorType
from app.modules.station.models import SearchQuery, SearchResult
from app.modules.station.service import StationSearch

router = APIRouter(prefix="/stations", tags=["station"])


class SearchParams(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=5.0, gt=0, le=200)
    vehicle_id: int | None = None
    connector_type: ConnectorType | None = None
    min_power_kw: float | None = Field(default=None, gt=0)


class FreePortOut(BaseModel):
    charge_point_id: str
    connector_id: int
    connector_type: ConnectorType
    max_power_kw: float
    charging_power_kw: float
    latitude: float
    longitude: float
    distance_km: float


def _view(result: SearchResult) -> FreePortOut:
    port = result.port
    return FreePortOut(
        charge_point_id=port.charge_point_id,
        connector_id=port.connector_id,
        connector_type=port.connector_type,
        max_power_kw=port.max_power_kw,
        charging_power_kw=result.charging_power_kw,
        latitude=port.latitude,
        longitude=port.longitude,
        distance_km=round(result.distance_km, 3),
    )


@router.get("/search", response_model=list[FreePortOut])
async def search_free_ports(
    params: Annotated[SearchParams, Query()],
    user: User = Depends(get_current_user),
    search: StationSearch = Depends(get_station_search),
):
    """Tìm đầu sạc rảnh gần vị trí; nếu có vehicle_id thì lọc theo đầu sạc của xe đó."""
    query = SearchQuery(**params.model_dump())
    return [_view(r) for r in await search.find_free_ports(user.id, query)]
