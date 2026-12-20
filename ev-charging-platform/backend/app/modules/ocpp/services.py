from dataclasses import dataclass

from app.modules.device.service import DeviceService
from app.modules.session.service import SessionService


@dataclass(frozen=True)
class OcppServices:
    """Các dịch vụ mà bộ xử lý bản tin OCPP cần dùng."""

    device: DeviceService
    session: SessionService
