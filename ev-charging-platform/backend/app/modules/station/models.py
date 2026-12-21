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
class SearchQuery:
    """Yêu cầu tìm đầu sạc của người dùng; `vehicle_id` (nếu có) chỉ về xe của chính họ."""

    latitude: float
    longitude: float
    radius_km: float
    connector_type: ConnectorType | None = None
    min_power_kw: float | None = None
    vehicle_id: int | None = None


@dataclass(frozen=True)
class SearchCriteria:
    """Điều kiện lọc cuối cùng, sau khi đã suy ra loại đầu sạc và công suất từ xe."""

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
