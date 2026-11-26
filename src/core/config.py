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

    # Connection strings and credentials come from the environment only.
    DATABASE_URL: str
    REDIS_URL: str
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str
    MINIO_SECRET_KEY: str
    MINIO_BUCKET_REPORTS: str = "reports"
    MINIO_BUCKET_EXPORTS: str = "exports"
    MINIO_BUCKET_IMPORTS: str = "imports"
    MINIO_SECURE: bool = False

    SMTP_HOST: str = "mailhog"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str
    SMTP_FROM: str = "noreply@production-control.local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
