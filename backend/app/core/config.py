from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration sourced from deployment environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+psycopg://homelab:change-me-for-local-development@localhost:5432/homelab_tycoon"
    )
    valkey_url: str = "redis://localhost:6379/0"
    api_version: str = "v1"
    auth_secure_cookie: bool = True
    auth_session_hours: int = Field(default=12, ge=1, le=168)
    auth_registration: Literal["public", "invitation", "approval", "closed"] = "public"
    auth_rate_window: int = Field(default=300, ge=30, le=3600)
    auth_peer_limit: int = Field(default=120, ge=1)
    auth_identity_limit: int = Field(default=8, ge=1)
    sim_poll_seconds: float = Field(default=1, ge=0.1, le=30)
    sim_world_batch: int = Field(default=32, ge=1, le=256)
    sim_task_batch: int = Field(default=32, ge=1, le=256)
    sim_diagnostic_retention_days: int = Field(default=7, ge=1, le=365)
    sim_diagnostic_max_pairs: int = Field(default=4096, ge=1, le=100_000)
    sim_diagnostic_maintenance_batch: int = Field(default=256, ge=1, le=256)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_starttls: bool = True
    smtp_sender: str = ""
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")


@lru_cache
def get_settings() -> Settings:
    return Settings()
