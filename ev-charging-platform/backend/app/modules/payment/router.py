from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user, require_admin
from app.modules.account.models import User
from app.modules.ledger.models import TransferKind
from app.modules.payment.dependencies import get_payment_service, require_webhook_secret
from app.modules.payment.models import OrderStatus
from app.modules.payment.service import PaymentService

router = APIRouter(tags=["payment"])


class OrderOut(BaseModel):
    id: int
    kind: TransferKind
    amount: int
    status: OrderStatus
    expires_at: datetime
    reference: str


class PaymentInstructionsOut(BaseModel):
    qr_url: str
    bank_id: str
    account_number: str
    account_name: str
    amount: int
    reference: str


@router.get("/me/orders", response_model=list[OrderOut])
async def list_my_orders(
    user: User = Depends(get_current_user), payments: PaymentService = Depends(get_payment_service)
):
    return await payments.list_mine(user.id)


@router.get("/me/orders/{order_id}/payment", response_model=PaymentInstructionsOut)
async def payment_instructions(
    order_id: int,
    user: User = Depends(get_current_user),
    payments: PaymentService = Depends(get_payment_service),
):
    return await payments.instructions(user.id, order_id)


class BankNotice(BaseModel):
    """Thông báo ngân hàng đã nhận tiền: nội dung chuyển khoản (mã tham chiếu của đơn) và số tiền."""

    reference: str = Field(min_length=1, max_length=64)
    amount: int = Field(gt=0)


class BankNoticeOut(BaseModel):
    order_id: int
    status: OrderStatus


@router.post("/payments/webhook", response_model=BankNoticeOut, dependencies=[Depends(require_webhook_secret)])
async def bank_webhook(notice: BankNotice, payments: PaymentService = Depends(get_payment_service)):
    order = await payments.mark_paid(notice.reference, notice.amount)
    return BankNoticeOut(order_id=order.id, status=order.status)


@router.post("/admin/orders/{order_id}/confirm", response_model=OrderOut, dependencies=[Depends(require_admin)])
async def confirm_order(order_id: int, payments: PaymentService = Depends(get_payment_service)):
    """Quản trị viên đã thấy tiền của đơn này về tài khoản ngân hàng: đánh dấu đã trả và ghi sổ."""
    return await payments.confirm_manually(order_id)
