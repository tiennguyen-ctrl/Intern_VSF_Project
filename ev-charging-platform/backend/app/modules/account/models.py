from dataclasses import dataclass

from app.modules.device.models import ConnectorType

ROLE_USER = "user"
ROLE_ADMIN = "admin"


@dataclass(frozen=True)
class User:
    id: int
    email: str
    full_name: str
    role: str
    password_hash: str
    id_tag: str  # mã gửi trong OCPP để trụ biết ai đang sạc; do hệ thống cấp, người dùng không phải nhớ


@dataclass(frozen=True)
class Vehicle:
    id: int
    user_id: int
    connector_type: ConnectorType
    max_power_kw: float
