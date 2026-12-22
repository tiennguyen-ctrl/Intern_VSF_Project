from fastapi import status

from app.http_errors import ErrorTable
from app.modules.payment.errors import (
    AmountMismatchError,
    InvalidOrderStateError,
    InvalidWebhookSecretError,
    OrderNotFoundError,
    OrderSourceReusedError,
    WebhookNotConfiguredError,
)

ORDER_NOT_FOUND = (
    "Không tìm thấy đơn thanh toán này trong tài khoản của bạn. Hãy kiểm tra lại mã đơn (xem GET /me/orders)."
)
ORDER_NOT_PENDING = (
    "Đơn này đã được trả hoặc đã hết hạn nên không còn thanh toán được. "
    "Hãy xem trạng thái các đơn ở GET /me/orders."
)
AMOUNT_MISMATCH = "Số tiền chuyển khác số tiền của đơn. Hãy chuyển đúng số tiền ghi trên đơn."
SOURCE_REUSED = (
    "Khoản này đã có một đơn khác nội dung (khác người dùng, loại hoặc số tiền). "
    "Hãy kiểm tra lại khoản cần thanh toán (xem GET /me/orders)."
)
BAD_WEBHOOK_SECRET = "Khóa bí mật của webhook thiếu hoặc sai. Hãy gửi đúng khóa trong header X-Webhook-Secret."
WEBHOOK_DISABLED = "Webhook thanh toán chưa được bật. Hãy đặt PAYMENT_WEBHOOK_SECRET trong cấu hình rồi khởi động lại."

ERRORS: ErrorTable = {
    OrderNotFoundError: (status.HTTP_404_NOT_FOUND, ORDER_NOT_FOUND),
    InvalidOrderStateError: (status.HTTP_409_CONFLICT, ORDER_NOT_PENDING),
    AmountMismatchError: (status.HTTP_422_UNPROCESSABLE_ENTITY, AMOUNT_MISMATCH),
    OrderSourceReusedError: (status.HTTP_409_CONFLICT, SOURCE_REUSED),
    InvalidWebhookSecretError: (status.HTTP_401_UNAUTHORIZED, BAD_WEBHOOK_SECRET),
    WebhookNotConfiguredError: (status.HTTP_503_SERVICE_UNAVAILABLE, WEBHOOK_DISABLED),
}
