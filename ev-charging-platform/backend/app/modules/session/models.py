from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NewSession:
    charge_point_id: str
    connector_id: int
    id_tag: str
    meter_start: int
    started_at: datetime


@dataclass(frozen=True)
class SessionStop:
    charge_point_id: str
    transaction_id: int
    meter_stop: int
    stopped_at: datetime
    reason: str


@dataclass(frozen=True)
class MeterSample:
    time: datetime
    measurand: str
    value: float
    unit: str
