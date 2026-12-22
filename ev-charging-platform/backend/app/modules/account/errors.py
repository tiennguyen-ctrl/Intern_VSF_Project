class DuplicateEmailError(Exception):
    """Email đã được đăng ký."""


class UserNotFoundError(Exception):
    """Không có người dùng này."""


class InvalidCredentialsError(Exception):
    """Sai email hoặc mật khẩu."""


class InvalidTokenError(Exception):
    """Token không hợp lệ hoặc đã hết hạn."""
