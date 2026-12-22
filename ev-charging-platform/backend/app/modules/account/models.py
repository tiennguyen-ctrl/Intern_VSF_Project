from dataclasses import dataclass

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

