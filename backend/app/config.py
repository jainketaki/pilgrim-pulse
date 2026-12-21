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
    pipeline_secret: SecretStr = SecretStr("")

    gemini_model: str = "gemini-3.5-flash-lite"
    groq_model: str = "openai/gpt-oss-120b"
    # Google search inside Gemini. The free plan answers 429 for it, so it is off until billing exists.
    gemini_search: bool = False
    # Answers with live web search and real sources. Each question uses about 10,000 tokens of a small free
    # daily allowance, so only the first few benchmark questions are asked. An empty model turns it off.
    groq_search_model: str = "openai/gpt-oss-20b"
    groq_search_questions: int = Field(8, ge=1, le=20)
    groq_search_seconds_between_calls: float = Field(75, ge=0, le=300)
    # Off: YouTube's developer policies forbid counting or ranking comments across channels (see BUILD_LOG.md).
    youtube_enabled: bool = False
    reddit_enabled: bool = False
    cors_origins: str = "http://localhost:5173"
    log_level: str = Field("INFO", pattern="^(DEBUG|INFO|WARNING|ERROR)$")

    # Gemini is paced for about 10 requests a minute, Groq for its 8,000 tokens a minute.
    ai_seconds_between_calls: float = Field(7, ge=0, le=120)
    groq_seconds_between_calls: float = Field(20, ge=0, le=120)
    run_time_limit_minutes: int = Field(20, ge=1, le=60)
    manual_run_cooldown_minutes: int = Field(30, ge=0, le=1440)

    @field_validator("database_url")
    @classmethod
    def _postgres_only(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith(("postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL must be a postgresql:// address")
        return value

    @field_validator("pipeline_secret")
    @classmethod
    def _strong_token(cls, value: SecretStr) -> SecretStr:
        if 0 < len(value.get_secret_value()) < 16:
            raise ValueError("PIPELINE_SECRET must have at least 16 characters")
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
