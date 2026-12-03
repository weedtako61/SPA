"""JWT signing and verification helpers for the admin session cookies."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.config import settings


class TokenError(ValueError):
    """Raised when an admin JWT is invalid or expired."""


def digest_jti(jti: str) -> str:
    return hashlib.sha256(jti.encode("utf-8")).hexdigest()


def create_token_pair(admin_id: int, role: str, session_id: str) -> dict[str, Any]:
    now = datetime.now(UTC)
    access_jti = secrets.token_urlsafe(24)
    refresh_jti = secrets.token_urlsafe(32)
    access_exp = now + timedelta(minutes=settings.access_token_minutes)
    refresh_exp = now + timedelta(days=settings.refresh_token_days)

    access_token = jwt.encode(
        {
            "sub": str(admin_id),
            "role": role,
            "sid": session_id,
            "jti": access_jti,
            "typ": "access",
            "iat": now,
            "exp": access_exp,
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    refresh_token = jwt.encode(
        {
            "sub": str(admin_id),
            "role": role,
            "sid": session_id,
            "jti": refresh_jti,
            "typ": "refresh",
            "iat": now,
            "exp": refresh_exp,
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "access_jti_hash": digest_jti(access_jti),
        "refresh_jti_hash": digest_jti(refresh_jti),
        "expires_at": refresh_exp,
    }


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub", "jti", "sid", "typ"]},
        )
    except jwt.InvalidTokenError as exc:
        raise TokenError("Недействительная или просроченная сессия") from exc
    if payload.get("typ") != expected_type:
        raise TokenError("Неверный тип токена")
    return payload


def set_auth_cookies(response: Any, pair: dict[str, Any]) -> None:
    secure = settings.cookie_secure
    common = {
        "secure": secure,
        "samesite": "strict",
        "path": "/api/v1/admin",
    }
    response.set_cookie(
        "aquaspa_access",
        pair["access_token"],
        httponly=True,
        max_age=settings.access_token_minutes * 60,
        **common,
    )
    response.set_cookie(
        "aquaspa_refresh",
        pair["refresh_token"],
        httponly=True,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/admin/auth",
        secure=secure,
        samesite="strict",
    )


def clear_auth_cookies(response: Any) -> None:
    response.delete_cookie(
        "aquaspa_access",
        path="/api/v1/admin",
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.delete_cookie(
        "aquaspa_refresh",
        path="/api/v1/admin/auth",
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.delete_cookie("aquaspa_csrf", path="/api/v1/admin", secure=settings.cookie_secure, samesite="strict")
