from dataclasses import dataclass
from typing import Protocol

from app.modules.ledger.models import TransferKind
from app.modules.payment.models import PaymentOrder
from app.modules.reservation.models import Reservation


@dataclass(frozen=True)
class PenaltyPolicy:
    """Mức phạt cố định (đồng) khi người dùng hủy muộn hoặc không đến; lấy từ cấu hình (xem config.py)."""

    late_cancel_fee: int
    no_show_fee: int

    def __post_init__(self) -> None:
        if self.late_cancel_fee <= 0 or self.no_show_fee <= 0:
            raise ValueError("Mức phạt phải lớn hơn 0")


class OrderCreator(Protocol):
    """Phần của dịch vụ thanh toán mà việc phạt cần dùng."""

    async def create_order(self, user_id: int, kind: TransferKind, amount: int, source_key: str) -> PaymentOrder: ...


class PenaltyCharger:
    """Người nghe sự kiện giữ chỗ (xem `ReservationListener`): hủy muộn hoặc no-show thì tạo đơn phạt cho người đặt.

    Khóa nguồn là mã giữ chỗ nên một giữ chỗ chỉ bị phạt một lần dù sự kiện có đến lặp.
    """

    def __init__(self, orders: OrderCreator, policy: PenaltyPolicy) -> None:
        self._orders = orders
        self._policy = policy

    async def on_late_cancel(self, reservation: Reservation) -> None:
        await self._charge(reservation, self._policy.late_cancel_fee)

    async def on_no_show(self, reservation: Reservation) -> None:
        await self._charge(reservation, self._policy.no_show_fee)

    async def _charge(self, reservation: Reservation, fee: int) -> None:
        await self._orders.create_order(reservation.user_id, TransferKind.PENALTY, fee, f"reservation:{reservation.id}")
