from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ConnectorStatus:
    charge_point_id: str
    connector_id: int
    status: str
    error_code: str
    updated_at: datetime
