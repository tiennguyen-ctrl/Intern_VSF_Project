from fastapi import status

from app.http_errors import ErrorTable
from app.modules.reservation.errors import (
    InvalidReservationStateError,
    InvalidTimeWindowError,
    ReservationNotFoundError,
    SlotTakenError,
    TimeWindowProblem,
    TooManyReservationsError,
    UnpaidPenaltyError,
)
from app.modules.reservation.policy import ReservationPolicy

UNPAID_PENALTY = (
    "Bạn còn khoản phạt chưa thanh toán nên chưa đặt chỗ mới được. "
    "Hãy xem các đơn ở GET /me/orders rồi trả bằng mã QR (GET /me/orders/{id}/payment)."
)
SLOT_TAKEN = (
    "Đầu sạc đã có người giữ chỗ trong khung giờ này. "
    "Hãy chọn khung giờ khác hoặc đầu sạc khác (xem GET /stations/search)."
)
NO_RESERVATION = (
    "Không tìm thấy giữ chỗ này trong tài khoản của bạn. "
    "Hãy kiểm tra lại mã giữ chỗ (xem GET /me/reservations)."
)


def _time_window_messages(policy: ReservationPolicy) -> dict[TimeWindowProblem, str]:
    days = policy.max_advance.total_seconds() / 86400
    hours = policy.max_duration.total_seconds() / 3600
    return {
        TimeWindowProblem.NO_TIMEZONE: (
            "Giờ bắt đầu hoặc giờ kết thúc thiếu múi giờ. Hãy gửi kèm múi giờ, ví dụ 2026-12-22T10:00:00+07:00."
        ),
        TimeWindowProblem.IN_THE_PAST: "Giờ bắt đầu đã qua. Hãy chọn giờ bắt đầu từ bây giờ trở đi.",
        TimeWindowProblem.TOO_FAR_AHEAD: f"Chỉ được đặt trước tối đa {days:g} ngày. Hãy chọn giờ bắt đầu gần hơn.",
        TimeWindowProblem.END_NOT_AFTER_START: (
            "Giờ kết thúc phải sau giờ bắt đầu. Hãy chọn lại giờ kết thúc muộn hơn."
        ),
        TimeWindowProblem.TOO_LONG: f"Khung giờ dài quá {hours:g} giờ cho phép. Hãy chọn khung giờ ngắn hơn.",
    }


def reservation_errors(policy: ReservationPolicy) -> ErrorTable:
    """Bảng lỗi của giữ chỗ; thông điệp nêu đúng các con số của `policy` đang áp dụng."""
    grace_minutes = policy.no_show_grace.total_seconds() / 60
    time_window = _time_window_messages(policy)
    return {
        SlotTakenError: (status.HTTP_409_CONFLICT, SLOT_TAKEN),
        UnpaidPenaltyError: (status.HTTP_409_CONFLICT, UNPAID_PENALTY),
        ReservationNotFoundError: (status.HTTP_404_NOT_FOUND, NO_RESERVATION),
        InvalidReservationStateError: (
            status.HTTP_409_CONFLICT,
            "Giữ chỗ này đã được dùng, đã hủy hoặc đã hết hạn nên không hủy được "
            f"(giữ chỗ tự hết hạn nếu bạn chưa bắt đầu sạc sau {grace_minutes:g} phút kể từ giờ bắt đầu). "
            "Nếu cần sạc, hãy đặt một giữ chỗ mới (POST /reservations).",
        ),
        TooManyReservationsError: (
            status.HTTP_409_CONFLICT,
            f"Bạn đang giữ tối đa {policy.max_active} chỗ cùng lúc. "
            "Hãy hủy bớt một giữ chỗ (xem GET /me/reservations, rồi DELETE /reservations/{id}) "
            "hoặc đợi giữ chỗ hết giờ.",
        ),
        InvalidTimeWindowError: (
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            lambda error: time_window[error.problem],
        ),
    }
