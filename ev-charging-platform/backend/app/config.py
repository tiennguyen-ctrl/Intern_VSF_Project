from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://ev:ev@localhost:5432/ev"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"
    heartbeat_interval_seconds: int = 30
    remote_command_timeout_seconds: float = 10.0


settings = Settings()
