from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class TransferKind(StrEnum):
    CHARGE = "charge"  # phí sạc
    PENALTY = "penalty"  # phí phạt hủy muộn hoặc no-show


@dataclass(frozen=True)
class Account:
    """Một tài khoản trong sổ cái (ví dụ tài khoản ngân hàng nhận tiền, tài khoản doanh thu)."""

    name: str


BANK = Account("system:bank")  # nguồn của mọi khoản tiền người dùng chuyển vào qua ngân hàng
REVENUE = Account("system:revenue")  # nơi ghi nhận doanh thu


@dataclass(frozen=True)
class NewTransfer:
    """Ghi nhận `amount` đồng đi từ `source` sang `target`. Cùng `idempotency_key` thì chỉ ghi một lần."""

    kind: TransferKind
    idempotency_key: str
    source: Account
    target: Account
    amount: int

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError("Số tiền phải lớn hơn 0")
        if self.source == self.target:
            raise ValueError("Tài khoản nguồn và đích phải khác nhau")


@dataclass(frozen=True)
class Transfer:
    id: int
    kind: TransferKind
    idempotency_key: str
    source: Account
    target: Account
    amount: int
    created_at: datetime

    def matches(self, request: NewTransfer) -> bool:
        """Đây có đúng là lần ghi mà `request` mô tả không (dùng khi gửi lại cùng khóa chống trùng)."""
        return (self.kind, self.source, self.target, self.amount) == (
            request.kind, request.source, request.target, request.amount)
