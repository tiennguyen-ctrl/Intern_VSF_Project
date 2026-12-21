from dataclasses import dataclass

from app.modules.device.service import DeviceService
from app.modules.ocpp.authorization import StartAuthorizer
from app.modules.session.service import SessionService


@dataclass(frozen=True)
class OcppServices:
    """Các dịch vụ mà bộ xử lý bản tin OCPP cần dùng."""

    device: DeviceService
    session: SessionService
    authorizer: StartAuthorizer
    heartbeat_interval_seconds: int  # khoảng thời gian trụ phải gửi Heartbeat, báo cho trụ khi BootNotification
