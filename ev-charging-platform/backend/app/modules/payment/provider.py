from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote, urlencode

from app.modules.payment.models import PaymentOrder


@dataclass(frozen=True)
class BankAccount:
    """Tài khoản ngân hàng nhận tiền. Trong demo là tài khoản giả đặt trong cấu hình, không phải tài khoản thật."""

    bank_id: str
    account_number: str
    account_name: str


@dataclass(frozen=True)
class PaymentInstructions:
    """Những gì người dùng cần để trả một đơn: ảnh QR và thông tin chuyển khoản thủ công."""

    qr_url: str
    bank_id: str
    account_number: str
    account_name: str
    amount: int
    reference: str  # nội dung chuyển khoản; ngân hàng báo về theo mã này


class PaymentProvider(Protocol):
    def instructions_for(self, order: PaymentOrder) -> PaymentInstructions: ...


class VietQrProvider:
    """Dựng link ảnh QR chuyển khoản dạng VietQR (img.vietqr.io) cho một đơn.

    Chỉ tạo hướng dẫn trả tiền; việc ngân hàng báo "đã nhận" là chuyện khác (webhook, ở bước sau). Dạng link dựa trên
    tài liệu của bên thứ ba, chưa đối chiếu tài liệu chính thức nên địa chỉ gốc và mẫu QR đều đặt được trong cấu hình.
    """

    def __init__(self, account: BankAccount, base_url: str, template: str) -> None:
        self._account = account
        self._base_url = base_url.rstrip("/")
        self._template = template

    def instructions_for(self, order: PaymentOrder) -> PaymentInstructions:
        account = self._account
        query = urlencode(
            {"amount": order.amount, "addInfo": order.reference, "accountName": account.account_name},
            quote_via=quote,
        )
        qr_url = f"{self._base_url}/{account.bank_id}-{account.account_number}-{self._template}.png?{query}"
        return PaymentInstructions(
            qr_url, account.bank_id, account.account_number, account.account_name, order.amount, order.reference
        )
