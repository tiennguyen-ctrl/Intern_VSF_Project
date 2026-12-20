class DuplicateEmailError(Exception):
    """Email đã được đăng ký."""


class UserNotFoundError(Exception):
    """Không có người dùng này."""


class VehicleNotFoundError(Exception):
    """Không có xe này của người dùng."""


class InvalidCredentialsError(Exception):
    """Sai email hoặc mật khẩu."""


class InvalidTokenError(Exception):
    """Token không hợp lệ hoặc đã hết hạn."""
