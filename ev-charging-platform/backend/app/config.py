from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://ev:ev@localhost:5432/ev"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"
    log_level: str = "INFO"
    heartbeat_interval_seconds: int = 30
    remote_command_timeout_seconds: float = 10.0
    # Bắt buộc đặt JWT_SECRET (không có mặc định): thiếu hoặc quá ngắn thì không khởi động được.
    jwt_secret: str = Field(min_length=MIN_JWT_SECRET_LENGTH)
    jwt_expire_minutes: int = 60
    # Giả định tạm (chưa có yêu cầu chính thức): quá số phút này sau giờ bắt đầu mà chưa sạc thì coi là no-show.
    reservation_grace_minutes: int = Field(default=15, ge=0)
    # Các giới hạn giữ chỗ dưới đây cũng là giả định tạm của nhóm, chưa có yêu cầu chính thức.
    reservation_max_duration_hours: float = Field(default=4.0, gt=0)
    reservation_max_advance_days: float = Field(default=7.0, gt=0)
    reservation_max_active: int = Field(default=3, ge=1)
    # Giả định tạm: hủy trong chừng này phút trước giờ bắt đầu (hoặc sau giờ bắt đầu) là hủy muộn và bị phạt.
    reservation_late_cancel_minutes: int = Field(default=30, ge=0)
    # Biểu giá cố định (đồng cho mỗi kWh), giả định tạm của nhóm; giá động đã hoãn sau MVP.
    tariff_vnd_per_kwh: int = Field(default=3_500, ge=1)
    # Mức phạt cố định (đồng), giả định tạm của nhóm, sẽ chỉnh sau.
    penalty_late_cancel_vnd: int = Field(default=10_000, ge=1)
    penalty_no_show_vnd: int = Field(default=20_000, ge=1)
    reservation_expiry_interval_seconds: float = Field(default=60.0, gt=0)  # chu kỳ quét giữ chỗ no-show
    # Tài khoản nhận tiền GIẢ dùng cho demo (không được đặt tài khoản thật) và dạng link ảnh QR VietQR.
    payment_bank_id: str = "VCB"
    payment_account_number: str = "0000000000"
    payment_account_name: str = "EV CHARGING DEMO"
    payment_qr_base_url: str = "https://img.vietqr.io/image"
    payment_qr_template: str = "compact2"
    # Giả định tạm: đơn không trả sau chừng này phút thì hết hạn (mặc định 24 giờ).
    # Khóa bí mật ngân hàng (giả) gửi kèm khi báo đã nhận tiền; không đặt thì webhook tắt.
    payment_webhook_secret: str | None = Field(default=None, min_length=16)
    payment_expiry_interval_seconds: float = Field(default=60.0, gt=0)  # chu kỳ quét đơn thanh toán quá hạn
    payment_order_lifetime_minutes: int = Field(default=1440, ge=1)
    admin_email: str | None = None
    admin_password: str | None = None


settings = Settings()
