from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration sourced from deployment environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+psycopg://homelab:change-me-for-local-development@localhost:5432/homelab_tycoon"
    )
    valkey_url: str = "redis://localhost:6379/0"
    api_version: str = "v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
