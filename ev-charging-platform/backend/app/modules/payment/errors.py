class OrderNotFoundError(Exception):
    """Không có đơn thanh toán này của người dùng."""


class InvalidOrderStateError(Exception):
    """Đơn không còn ở trạng thái chờ thanh toán (đã trả, đã hết hạn)."""


class OrderSourceReusedError(Exception):
    """Khóa nguồn đã có một đơn khác nội dung (khác người dùng, loại hoặc số tiền)."""


class AmountMismatchError(Exception):
    """Số tiền ngân hàng báo về khác số tiền của đơn."""


class InvalidWebhookSecretError(Exception):
    """Thông báo từ ngân hàng thiếu khóa bí mật hoặc sai khóa."""


class WebhookNotConfiguredError(Exception):
    """Chưa đặt khóa bí mật cho webhook nên không nhận thông báo từ ngân hàng."""
