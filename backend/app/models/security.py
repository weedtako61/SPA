"""Persisted admin session and login lockout records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UTCDateTime, utc_now


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"), index=True
    )
    access_jti_hash: Mapped[str] = mapped_column(String(64), unique=True)
    refresh_jti_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class AdminLoginAttempt(Base):
    __tablename__ = "admin_login_attempts"

    identity_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    window_started_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    locked_until: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
