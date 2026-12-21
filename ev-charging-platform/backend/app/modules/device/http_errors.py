from fastapi import status

from app.http_errors import ErrorTable
from app.modules.device.errors import ChargePointNotFoundError, DuplicateChargePointError

CHARGE_POINT_EXISTS = "Mã trụ hoặc mã đầu sạc đã tồn tại. Hãy dùng mã khác (xem GET /charge-points)."
NO_CHARGER = (
    "Không tìm thấy trụ hoặc đầu sạc này. "
    "Hãy kiểm tra lại charge_point_id và connector_id (xem GET /stations/search)."
)

ERRORS: ErrorTable = {
    DuplicateChargePointError: (status.HTTP_409_CONFLICT, CHARGE_POINT_EXISTS),
    ChargePointNotFoundError: (status.HTTP_404_NOT_FOUND, NO_CHARGER),
}
