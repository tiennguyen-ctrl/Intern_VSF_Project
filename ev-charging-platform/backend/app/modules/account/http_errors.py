from fastapi import status

from app.http_errors import ErrorTable
from app.modules.account.errors import DuplicateEmailError, InvalidCredentialsError, VehicleNotFoundError

EMAIL_TAKEN = "Email này đã được đăng ký. Hãy đăng nhập (POST /auth/login) hoặc dùng email khác."
BAD_CREDENTIALS = "Sai email hoặc mật khẩu. Hãy kiểm tra lại, hoặc đăng ký tài khoản mới (POST /auth/register)."
VEHICLE_NOT_FOUND = "Không tìm thấy xe này trong tài khoản của bạn. Hãy kiểm tra lại vehicle_id (xem GET /me/vehicles)."

ERRORS: ErrorTable = {
    DuplicateEmailError: (status.HTTP_409_CONFLICT, EMAIL_TAKEN),
    InvalidCredentialsError: (status.HTTP_401_UNAUTHORIZED, BAD_CREDENTIALS),
    VehicleNotFoundError: (status.HTTP_404_NOT_FOUND, VEHICLE_NOT_FOUND),
}
