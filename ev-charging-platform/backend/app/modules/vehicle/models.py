from dataclasses import dataclass

from app.modules.device.models import ConnectorType


@dataclass(frozen=True)
class Vehicle:
    id: int
    user_id: int
    connector_type: ConnectorType
    max_power_kw: float
