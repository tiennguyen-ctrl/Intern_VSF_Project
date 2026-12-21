from datetime import datetime, UTC


def utc_now() -> datetime:
    """Giờ hiện tại theo UTC, có múi giờ. Mọi nơi cần "bây giờ" dùng hàm này."""
    return datetime.now(UTC)
