from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://ev:ev@localhost:5432/ev"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"
    heartbeat_interval_seconds: int = 30
    remote_command_timeout_seconds: float = 10.0
    # Giá trị mặc định chỉ để chạy thử trên máy; đặt JWT_SECRET riêng khi triển khai.
    jwt_secret: str = "dev-only-secret-change-me-0123456789"
    jwt_expire_minutes: int = 60
    admin_email: str | None = None
    admin_password: str | None = None


settings = Settings()
