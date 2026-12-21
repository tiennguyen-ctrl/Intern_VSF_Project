class IdempotencyKeyReusedError(Exception):
    """Khóa chống trùng đã dùng cho một lần ghi khác (khác loại, tài khoản hoặc số tiền)."""
