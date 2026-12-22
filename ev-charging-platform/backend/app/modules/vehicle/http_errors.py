from fastapi import status

from app.http_errors import ErrorTable
from app.modules.vehicle.errors import VehicleNotFoundError

VEHICLE_NOT_FOUND = "Không tìm thấy xe này trong tài khoản của bạn. Hãy kiểm tra lại vehicle_id (xem GET /me/vehicles)."

ERRORS: ErrorTable = {
    VehicleNotFoundError: (status.HTTP_404_NOT_FOUND, VEHICLE_NOT_FOUND),
}
