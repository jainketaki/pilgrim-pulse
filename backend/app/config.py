"""All settings come from environment variables (or a local, git-ignored .env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = ""
    gemini_api_key: str = ""
    groq_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    groq_model: str = "openai/gpt-oss-120b"
    # Paced for a limit of about 10 requests a minute.
    ai_seconds_between_calls: float = 7
    youtube_api_key: str = ""
    stackexchange_key: str = ""
    admin_token: str = ""
    reddit_enabled: bool = False
    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
