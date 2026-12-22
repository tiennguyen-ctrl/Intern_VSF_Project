from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class ReservationPolicy:
    """Các giới hạn của giữ chỗ, đặt ở một nơi và lấy từ cấu hình (xem config.py)."""

    max_duration: timedelta  # một giữ chỗ dài tối đa
    max_advance: timedelta  # được đặt trước giờ bắt đầu tối đa bao lâu
    max_active: int  # số giữ chỗ đang giữ cùng lúc của một người
    no_show_grace: timedelta  # quá ngần này sau giờ bắt đầu mà chưa sạc thì coi là no-show
    late_cancel_window: timedelta  # hủy trong ngần này trước giờ bắt đầu (hoặc sau giờ bắt đầu) là hủy muộn
