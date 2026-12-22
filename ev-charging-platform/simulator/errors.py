"""Lỗi của trụ giả lập."""


class StartRefusedError(Exception):
    """Server không cho bắt đầu sạc (ví dụ đầu sạc đang được người khác giữ chỗ)."""

    def __init__(self, id_tag: str, status: str) -> None:
        super().__init__(f"server từ chối idTag {id_tag!r} bắt đầu sạc: {status}")
        self.status = status
