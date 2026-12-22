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
class ChargingSession:
    """Một phiên sạc đã lưu. Số đo cuối, giờ dừng và lý do chỉ có sau khi dừng; giữ lần dừng đầu tiên."""

    transaction_id: int
    charge_point_id: str
    connector_id: int
    id_tag: str
    meter_start: int
    started_at: datetime
    meter_stop: int | None = None
    stopped_at: datetime | None = None
    stop_reason: str | None = None

    @property
    def energy_wh(self) -> int:
        """Điện năng đã sạc (Wh) của phiên đã dừng; phiên đang chạy thì chưa tính được."""
        if self.meter_stop is None:
            raise ValueError(f"Phiên {self.transaction_id} chưa dừng nên chưa biết điện năng")
        return self.meter_stop - self.meter_start


@dataclass(frozen=True)
class MeterSample:
    time: datetime
    measurand: str
    value: float
    unit: str
