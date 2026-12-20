from dataclasses import dataclass

from app.modules.device.models import ConnectorType


@dataclass(frozen=True)
class FreePort:
    """Một đầu sạc đang rảnh, kèm vị trí trụ chứa nó."""

    charge_point_id: str
    latitude: float
    longitude: float
    connector_id: int
    connector_type: ConnectorType
    max_power_kw: float


@dataclass(frozen=True)
class SearchCriteria:
    latitude: float
    longitude: float
    radius_km: float
    connector_type: ConnectorType | None = None
    min_power_kw: float | None = None
    vehicle_max_power_kw: float | None = None


@dataclass(frozen=True)
class SearchResult:
    port: FreePort
    distance_km: float
    charging_power_kw: float
