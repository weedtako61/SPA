"""Typed application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings. Production secrets must be supplied through the environment."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite+aiosqlite:///./aquaspa.db"
    secret_key: str = "development-only-change-this-secret-key"
    currency: str = "RUB"
    salon_timezone: str = "Europe/Moscow"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:5174"]
    media_root: str = "media"
    policy_version: str = "2026-12-03"
    health_notes_retention_days: int = 30

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("sqlite+aiosqlite:///"):
            raise ValueError("This deployment is configured for SQLite via aiosqlite")
        return value

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        normalized = value.upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("CURRENCY must be a three-letter ISO currency code")
        return normalized

    @field_validator("salon_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {value}") from exc
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> Settings:
        if self.app_env == "production":
            if (
                len(self.secret_key) < 32
                or self.secret_key.startswith(("development-", "replace-this"))
            ):
                raise ValueError("Production SECRET_KEY must be a random value of 32+ characters")
            if any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production CORS_ORIGINS must contain HTTPS origins only")
        if self.health_notes_retention_days < 1:
            raise ValueError("HEALTH_NOTES_RETENTION_DAYS must be positive")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
