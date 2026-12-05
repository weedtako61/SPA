"""Typed application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Runtime settings. Production secrets must be supplied through environment variables."""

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
    phone_default_region: str = "RU"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
    ]
    media_root: str = "media"
    public_web_url: str = "http://localhost:5173"
    policy_version: str = "2026-12-03"
    health_notes_retention_days: int = 30

    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14
    cookie_secure: bool = False
    login_lockout_threshold: int = 5
    login_lockout_minutes: int = 15

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True

    turnstile_secret_key: str | None = None

    @field_validator("public_web_url")
    @classmethod
    def validate_public_web_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("PUBLIC_WEB_URL must be an absolute HTTP(S) URL")
        return value.rstrip("/")

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("sqlite+aiosqlite:///"):
            raise ValueError("This deployment is configured for SQLite via aiosqlite")
        return value

    @field_validator("phone_default_region")
    @classmethod
    def validate_phone_default_region(cls, value: str) -> str:
        import phonenumbers

        normalized = value.strip().upper()
        if normalized not in phonenumbers.SUPPORTED_REGIONS:
            raise ValueError("PHONE_DEFAULT_REGION must be a supported ISO region code")
        return normalized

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
    def validate_settings(self) -> Settings:
        if self.access_token_minutes < 1 or self.refresh_token_days < 1:
            raise ValueError("JWT lifetimes must be positive")
        if self.login_lockout_threshold < 1 or self.login_lockout_minutes < 1:
            raise ValueError("Login lockout settings must be positive")
        if self.health_notes_retention_days < 1:
            raise ValueError("HEALTH_NOTES_RETENTION_DAYS must be positive")
        smtp_values = (self.smtp_host, self.smtp_from_email)
        if any(smtp_values) and not all(smtp_values):
            raise ValueError("SMTP_HOST and SMTP_FROM_EMAIL must be configured together")
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise ValueError("SMTP_USERNAME and SMTP_PASSWORD must be configured together")
        if self.app_env == "production":
            if (
                len(self.secret_key) < 32
                or self.secret_key.startswith(("development-", "replace-this"))
            ):
                raise ValueError("Production SECRET_KEY must be a random value of 32+ characters")
            if any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production CORS_ORIGINS must contain HTTPS origins only")
            if not self.public_web_url.startswith("https://"):
                raise ValueError("Production PUBLIC_WEB_URL must use HTTPS")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be enabled in production")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        """Return normalized browser origins, including local loopback aliases in dev."""
        origins = [*self.cors_origins, self.public_web_url]
        normalized = list(dict.fromkeys(
            origin.rstrip("/") for origin in origins if origin
        ))
        if self.is_production:
            return normalized

        # localhost and 127.0.0.1 are different browser origins. For local
        # development only, allow equivalent loopback names on the same port.
        loopback_hosts = {"localhost", "127.0.0.1", "::1"}
        aliases: list[str] = []
        for origin in normalized:
            parsed = urlsplit(origin)
            if parsed.scheme not in {"http", "https"} or parsed.hostname not in loopback_hosts:
                continue
            try:
                port = parsed.port
            except ValueError:
                continue
            for host in loopback_hosts:
                authority = f"[{host}]" if ":" in host else host
                if port is not None:
                    authority = f"{authority}:{port}"
                aliases.append(f"{parsed.scheme}://{authority}")
        return list(dict.fromkeys([*normalized, *aliases]))

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
