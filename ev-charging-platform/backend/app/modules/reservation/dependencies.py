from datetime import timedelta

from app.config import settings
from app.modules.reservation.policy import ReservationPolicy


def build_reservation_policy() -> ReservationPolicy:
    return ReservationPolicy(
        max_duration=timedelta(hours=settings.reservation_max_duration_hours),
        max_advance=timedelta(days=settings.reservation_max_advance_days),
        max_active=settings.reservation_max_active,
        no_show_grace=timedelta(minutes=settings.reservation_grace_minutes),
        late_cancel_window=timedelta(minutes=settings.reservation_late_cancel_minutes),
    )
