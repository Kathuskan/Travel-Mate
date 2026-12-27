from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = (
        "postgresql+psycopg://travelmate:travelmate_dev_password@localhost:5432/travelmate"
    )

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    MINIO_ENDPOINT: str = "http://localhost:9000"
    MINIO_ROOT_USER: str = "minioadmin"
    MINIO_ROOT_PASSWORD: str = "minioadmin_dev_password"
    MINIO_BUCKET: str = "travel-mate"
    MINIO_USE_SSL: bool = False

    ROUTING_PROVIDER: str = "mock"
    ORS_BASE_URL: str = "https://api.openrouteservice.org"
    ORS_API_KEY: str = ""

    ADMIN_API_KEY: str = "change_me_to_a_strong_admin_api_key"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
