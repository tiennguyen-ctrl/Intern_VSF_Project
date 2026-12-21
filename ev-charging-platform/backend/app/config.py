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
    reservation_expiry_interval_seconds: float = Field(default=60.0, gt=0)  # chu kỳ quét giữ chỗ no-show
    admin_email: str | None = None
    admin_password: str | None = None


settings = Settings()
