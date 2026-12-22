from datetime import timedelta

from app.modules.reservation.policy import ReservationPolicy

# Chính sách dùng chung cho test, cùng giá trị mặc định của ứng dụng.
POLICY = ReservationPolicy(
    max_duration=timedelta(hours=4),
    max_advance=timedelta(days=7),
    max_active=3,
    no_show_grace=timedelta(minutes=15),
    late_cancel_window=timedelta(minutes=30),
)
