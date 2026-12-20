class DuplicateChargePointError(Exception):
    """Mã trụ đã được đăng ký."""


class ChargePointNotFoundError(Exception):
    """Không có trụ với mã này."""


class AuthenticationFailedError(Exception):
    """Trụ chưa đăng ký hoặc sai khóa xác thực."""
