from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_ENV: str = "local"

    DATABASE_URL: str = (
        "postgresql+asyncpg://production_control:production_control@postgres:5432/production_control"
    )

    REDIS_URL: str = "redis://redis:6379/0"

    CELERY_BROKER_URL: str = "amqp://production_control:production_control@rabbitmq:5672//"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/1"

    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET_REPORTS: str = "reports"
    MINIO_BUCKET_EXPORTS: str = "exports"
    MINIO_BUCKET_IMPORTS: str = "imports"
    MINIO_SECURE: bool = False

    SMTP_HOST: str = "mailhog"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@production-control.local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
