"""Settings from environment variables (or a local, git-ignored .env), checked at startup."""
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # hide_input_in_errors keeps secret values out of validation messages.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    gemini_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    youtube_api_key: SecretStr = SecretStr("")
    stackexchange_key: SecretStr = SecretStr("")
    admin_token: SecretStr = SecretStr("")

    gemini_model: str = "gemini-2.5-flash-lite"
    groq_model: str = "openai/gpt-oss-120b"
    reddit_enabled: bool = False
    cors_origins: str = "http://localhost:5173"
    log_level: str = Field("INFO", pattern="^(DEBUG|INFO|WARNING|ERROR)$")

    # Paced for a limit of about 10 requests a minute.
    ai_seconds_between_calls: float = Field(7, ge=0, le=120)
    run_time_limit_minutes: int = Field(20, ge=1, le=60)
    manual_run_cooldown_minutes: int = Field(30, ge=0, le=1440)

    @field_validator("database_url")
    @classmethod
    def _postgres_only(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith(("postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL must be a postgresql:// address")
        return value

    @field_validator("admin_token")
    @classmethod
    def _strong_token(cls, value: SecretStr) -> SecretStr:
        if 0 < len(value.get_secret_value()) < 16:
            raise ValueError("ADMIN_TOKEN must have at least 16 characters")
        return value

    @field_validator("cors_origins")
    @classmethod
    def _explicit_origins(cls, value: str) -> str:
        for origin in filter(None, map(str.strip, value.split(","))):
            if not origin.startswith(("http://", "https://")):
                raise ValueError("CORS_ORIGINS must list full addresses such as https://example.com")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
