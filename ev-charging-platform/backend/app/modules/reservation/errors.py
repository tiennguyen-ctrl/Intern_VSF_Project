from enum import StrEnum


class SlotTakenError(Exception):
    """Đầu sạc đã có người giữ chỗ trong khung giờ này."""


class ReservationNotFoundError(Exception):
    """Không có giữ chỗ này của người dùng."""


class InvalidReservationStateError(Exception):
    """Giữ chỗ không còn ở trạng thái cho phép thao tác (đã dùng, đã hủy hoặc đã hết hạn)."""


class ConnectorReservedError(Exception):
    """Đầu sạc đang được giữ hoặc đang được dùng theo giữ chỗ của người khác."""

    def __init__(self, charge_point_id: str, connector_id: int) -> None:
        super().__init__(f"Đầu sạc {charge_point_id}/{connector_id} đang có giữ chỗ của người khác")


class TooManyReservationsError(Exception):
    """Người dùng đang giữ quá số giữ chỗ cho phép cùng lúc."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"Đã đạt giới hạn {limit} giữ chỗ")
        self.limit = limit


class UnpaidPenaltyError(Exception):
    """Người dùng còn khoản phạt chưa thanh toán nên chưa được đặt chỗ mới."""

    def __init__(self, user_id: int) -> None:
        super().__init__(f"Người dùng {user_id} còn khoản phạt chưa thanh toán")


class TimeWindowProblem(StrEnum):
    NO_TIMEZONE = "no_timezone"
    IN_THE_PAST = "in_the_past"
    TOO_FAR_AHEAD = "too_far_ahead"
    END_NOT_AFTER_START = "end_not_after_start"
    TOO_LONG = "too_long"


class InvalidTimeWindowError(Exception):
    """Khung giờ giữ chỗ không hợp lệ; `problem` cho biết vì sao (lời giải thích cho người dùng nằm ở http_errors)."""

    def __init__(self, problem: TimeWindowProblem) -> None:
        super().__init__(problem.value)
        self.problem = problem
