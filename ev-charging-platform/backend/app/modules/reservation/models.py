from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class ReservationStatus(StrEnum):
    HELD = "held"
    USED = "used"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True)
class NewReservation:
    user_id: int
    charge_point_id: str
    connector_id: int
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True)
class Reservation:
    id: int
    user_id: int
    charge_point_id: str
    connector_id: int
    starts_at: datetime
    ends_at: datetime
    status: ReservationStatus
