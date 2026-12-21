from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


@dataclass(frozen=True)
class ConnectorStatus:
    charge_point_id: str
    connector_id: int
    status: str
    error_code: str
    updated_at: datetime


ERROR_CODE_NONE = "NoError"


class ConnectionState(StrEnum):
    """Trạng thái kết nối của trụ với hệ thống; khớp CHECK của cột connection trong schema."""

    ONLINE = "online"
    OFFLINE = "offline"


class ConnectorState(StrEnum):
    """Trạng thái đầu sạc theo OCPP 1.6 (ChargePointStatus)."""

    AVAILABLE = "Available"
    PREPARING = "Preparing"
    CHARGING = "Charging"
    SUSPENDED_EVSE = "SuspendedEVSE"
    SUSPENDED_EV = "SuspendedEV"
    FINISHING = "Finishing"
    RESERVED = "Reserved"
    UNAVAILABLE = "Unavailable"
    FAULTED = "Faulted"


@dataclass(frozen=True)
class ChargePoint:
    """Một trụ sạc đã đăng ký (không gồm khóa xác thực)."""

    id: str
    vendor: str | None
    model: str | None
    connection: ConnectionState
    latitude: float | None
    longitude: float | None
    last_seen: datetime | None
    registered_at: datetime


class ConnectorType(StrEnum):
    TYPE2 = "Type2"
    CCS2 = "CCS2"
    CHADEMO = "CHAdeMO"
    GBT = "GB/T"


@dataclass(frozen=True)
class ConnectorSpec:
    connector_id: int
    connector_type: ConnectorType
    max_power_kw: float


@dataclass(frozen=True)
class ChargePointRegistration:
    """Thông tin quản trị viên nhập khi đăng ký một trụ."""

    id: str
    auth_key: str
    latitude: float | None = None
    longitude: float | None = None
    connectors: list[ConnectorSpec] = field(default_factory=list)


@dataclass(frozen=True)
class NewChargePoint:
    id: str
    auth_key_hash: str
    latitude: float | None
    longitude: float | None
    connectors: list[ConnectorSpec]
