"""Gọi API của backend để đăng ký trụ giả lập bằng tài khoản quản trị."""
import json
import urllib.error
import urllib.request
from datetime import datetime, timedelta, UTC

from config import ADMIN_EMAIL, ADMIN_PASSWORD, API_URL

CONFLICT = 409
DEMO_PASSWORD = "demo-password-1"
RESERVATION_START_DELAY = timedelta(seconds=30)
RESERVATION_LENGTH = timedelta(minutes=30)
# Trụ giả lập đặt quanh Hồ Gươm (Hà Nội), mỗi trụ cách nhau khoảng 1 km.
BASE_LATITUDE, BASE_LONGITUDE, SPACING_DEGREES = 21.0285, 105.8542, 0.01
CONNECTOR_PROFILES = [
    [("CCS2", 150.0), ("Type2", 22.0)],
    [("CCS2", 60.0), ("CHAdeMO", 50.0)],
    [("Type2", 11.0), ("Type2", 22.0)],
]


def charge_point_credentials(index: int) -> tuple[str, str]:
    return f"CP{index:03d}", f"secret-key-{index}"


def request_json(
    method: str, path: str, body: dict | None = None, token: str | None = None, headers: dict | None = None
) -> dict:
    headers = {"Content-Type": "application/json", **(headers or {})}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(f"{API_URL}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def post_json(path: str, body: dict, token: str | None = None, headers: dict | None = None) -> dict:
    return request_json("POST", path, body, token, headers)


def admin_token() -> str:
    return post_json("/auth/login", {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})["access_token"]


def charge_point_registration(index: int) -> dict:
    charge_point_id, key = charge_point_credentials(index)
    profile = CONNECTOR_PROFILES[(index - 1) % len(CONNECTOR_PROFILES)]
    return {
        "id": charge_point_id,
        "auth_key": key,
        "latitude": BASE_LATITUDE + (index - 1) * SPACING_DEGREES,
        "longitude": BASE_LONGITUDE + (index - 1) * SPACING_DEGREES,
        "connectors": [
            {"connector_id": number, "connector_type": kind, "max_power_kw": power}
            for number, (kind, power) in enumerate(profile, start=1)
        ],
    }


def register(index: int) -> None:
    try:
        post_json("/charge-points", charge_point_registration(index), admin_token())
    except urllib.error.HTTPError as error:
        if error.code != CONFLICT:  # đã đăng ký từ trước thì bỏ qua
            raise


def ensure_demo_user(email: str, full_name: str) -> str:
    """Đăng ký tài khoản demo nếu chưa có, rồi đăng nhập; trả về access token."""
    try:
        post_json("/auth/register", {"email": email, "password": DEMO_PASSWORD, "full_name": full_name})
    except urllib.error.HTTPError as error:
        if error.code != CONFLICT:  # tài khoản đã có từ lần chạy trước
            raise
    return post_json("/auth/login", {"email": email, "password": DEMO_PASSWORD})["access_token"]


def reserve_first_connector(index: int, token: str) -> None:
    """Giữ chỗ đầu sạc 1 của trụ `index` bắt đầu sau ít giây và kéo dài một khoảng ngắn."""
    starts_at = datetime.now(UTC) + RESERVATION_START_DELAY
    post_json("/reservations", {
        "charge_point_id": charge_point_credentials(index)[0],
        "connector_id": 1,
        "starts_at": starts_at.isoformat(),
        "ends_at": (starts_at + RESERVATION_LENGTH).isoformat(),
    }, token)


def holder_id_tag(index: int) -> str:
    """Giữ chỗ đầu sạc 1 của trụ `index` cho một tài khoản demo và trả về idTag của tài khoản đó."""
    token = ensure_demo_user(f"demo-holder-{index}@example.com", f"Demo {index}")
    reserve_first_connector(index, token)
    return request_json("GET", "/me", token=token)["id_tag"]
