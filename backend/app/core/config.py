from functools import lru_cache
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "dev"
    app_name: str = "NearBite API"
    database_url: str = "sqlite:///./nearbite_dev.db"
    redis_url: str | None = None

    jwt_secret_key: str = "nearbite-dev-only-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    otp_expire_minutes: int = 10
    otp_max_attempts: int = 5

    groq_api_key: str | None = None
    groq_model: str = "llama-3.1-8b-instant"
    whisper_provider: str | None = None
    whisper_api_key: str | None = None
    whisper_api_url: str | None = None
    ocr_provider: str | None = None
    ocr_api_key: str | None = None
    ocr_api_url: str | None = None

    n8n_service_api_key: str | None = None
    n8n_chatbot_webhook_url: str | None = None
    n8n_chatbot_auth_token: str | None = None
    n8n_chatbot_timeout_seconds: float = Field(default=15.0, gt=0, le=120.0)

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @field_validator("cors_origins")
    @classmethod
    def strip_cors_origins(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_dev_or_test(self) -> bool:
        return self.app_env.lower() in {"dev", "development", "test", "local"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
