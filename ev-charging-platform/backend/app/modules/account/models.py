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


@dataclass(frozen=True)
class Vehicle:
    id: int
    user_id: int
    connector_type: ConnectorType
    max_power_kw: float
