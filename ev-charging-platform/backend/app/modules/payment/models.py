from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.modules.ledger.models import TransferKind


class OrderStatus(StrEnum):
    PENDING = "pending"  # chờ người dùng quét QR và trả
    PAID = "paid"
    EXPIRED = "expired"  # quá hạn mà chưa trả


@dataclass(frozen=True)
class NewPaymentOrder:
    """Một khoản người dùng cần trả. `source_key` nói khoản này sinh ra từ đâu (ví dụ "reservation:12",
    "session:7"); cùng khóa thì chỉ có một đơn, nên sự kiện bị gửi lặp không tạo đơn đôi."""

    user_id: int
    kind: TransferKind
    amount: int  # đồng, số nguyên
    source_key: str
    expires_at: datetime

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError("Số tiền phải lớn hơn 0")
        if not self.source_key.strip():
            raise ValueError("Đơn phải có khóa nguồn")


@dataclass(frozen=True)
class PaymentOrder:
    id: int
    user_id: int
    kind: TransferKind
    amount: int
    source_key: str
    expires_at: datetime
    status: OrderStatus
    reference: str  # nội dung chuyển khoản để đối chiếu; do hệ thống cấp

    def matches(self, request: NewPaymentOrder) -> bool:
        """Đơn này có đúng là đơn mà `request` mô tả không (dùng khi cùng khóa nguồn được tạo lại)."""
        return (self.user_id, self.kind, self.amount) == (request.user_id, request.kind, request.amount)
