from collections.abc import Callable
from contextlib import suppress
from datetime import datetime, timedelta

from app.clock import utc_now
from app.modules.ledger.models import BANK, REVENUE, NewTransfer, TransferKind
from app.modules.ledger.repository import LedgerRepository
from app.modules.payment.errors import AmountMismatchError, InvalidOrderStateError
from app.modules.payment.models import NewPaymentOrder, OrderStatus, PaymentOrder
from app.modules.payment.provider import PaymentInstructions, PaymentProvider
from app.modules.payment.repository import PaymentOrderRepository


# Chỉ phí sạc mới hết hạn. Đơn phạt thì không: hết hạn là không trả được nữa, người nợ sẽ thoát nợ hoặc bị chặn mãi.
EXPIRING_KIND = TransferKind.CHARGE


class PaymentService:
    def __init__(
        self,
        orders: PaymentOrderRepository,
        ledger: LedgerRepository,
        provider: PaymentProvider,
        order_lifetime: timedelta,
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._orders = orders
        self._ledger = ledger
        self._provider = provider
        self._order_lifetime = order_lifetime
        self._clock = clock

    async def create_order(self, user_id: int, kind: TransferKind, amount: int, source_key: str) -> PaymentOrder:
        """Tạo đơn cho một khoản phải trả; gọi lại với cùng `source_key` thì trả lại đơn cũ."""
        request = NewPaymentOrder(user_id, kind, amount, source_key, self._clock() + self._order_lifetime)
        return await self._orders.add(request)

    async def list_mine(self, user_id: int) -> list[PaymentOrder]:
        return await self._orders.list_for_user(user_id)

    async def has_unpaid_penalty(self, user_id: int) -> bool:
        return await self._orders.has_unpaid_penalty(user_id)

    async def instructions(self, user_id: int, order_id: int) -> PaymentInstructions:
        """Hướng dẫn trả (QR và thông tin chuyển khoản) của một đơn còn chờ thanh toán."""
        order = await self._orders.get(user_id, order_id)
        if order.status is not OrderStatus.PENDING:
            raise InvalidOrderStateError(order_id)
        return self._provider.instructions_for(order)

    async def mark_paid(self, reference: str, amount: int) -> PaymentOrder:
        """Ngân hàng báo đã nhận `amount` đồng với nội dung `reference`. Báo lặp thì không ghi sổ thêm."""
        order = await self._orders.get_by_reference(reference)
        if order.status is OrderStatus.PAID:
            return order
        if order.status is not OrderStatus.PENDING:
            raise InvalidOrderStateError(order.id)
        if amount != order.amount:
            raise AmountMismatchError(f"Đơn {order.id} cần {order.amount} đồng, nhận {amount}")
        # Ghi sổ trước, đổi trạng thái sau: nếu dừng giữa chừng thì lần báo lại ghi sổ lại (không trùng nhờ khóa
        # chống trùng) rồi mới đổi trạng thái, nên không bao giờ có đơn 'paid' mà thiếu bút toán.
        await self._ledger.transfer(NewTransfer(order.kind, f"payment-order:{order.id}", BANK, REVENUE, order.amount))
        return await self._set_paid(order)

    async def confirm_manually(self, order_id: int) -> PaymentOrder:
        """Quản trị viên xác nhận đã thấy tiền về tài khoản (khi ngân hàng chưa tự báo); ghi sổ như ngân hàng báo."""
        order = await self._orders.get_by_id(order_id)
        return await self.mark_paid(order.reference, order.amount)

    async def expire_overdue(self) -> int:
        """Chuyển đơn phí sạc quá hạn mà chưa trả sang 'expired' (đơn phạt không hết hạn); trả về số đơn đã chuyển."""
        expired = 0
        for order in await self._orders.list_overdue(self._clock(), EXPIRING_KIND):
            with suppress(InvalidOrderStateError):  # vừa được trả giữa chừng: bỏ qua
                await self._orders.change_status(order.id, OrderStatus.PENDING, OrderStatus.EXPIRED)
                expired += 1
        return expired

    async def _set_paid(self, order: PaymentOrder) -> PaymentOrder:
        try:
            return await self._orders.change_status(order.id, OrderStatus.PENDING, OrderStatus.PAID)
        except InvalidOrderStateError:
            latest = await self._orders.get_by_reference(order.reference)
            if latest.status is OrderStatus.PAID:  # một lần báo khác vừa xử lý xong: coi như thành công
                return latest
            raise
