"""Authentication, role authorization, and double-submit CSRF dependencies."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.models import AdminSession, AdminUser
from app.security.tokens import TokenError, decode_token, digest_jti

logger = logging.getLogger("aquaspa.security")


_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _origin_tuple(value: str) -> tuple[str, str, int] | None:
    """Parse a strict browser origin into scheme, hostname and effective port."""
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            return None
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return parsed.scheme.lower(), parsed.hostname.lower(), port
    except ValueError:
        return None


def is_allowed_origin(origin: str) -> bool:
    """Check exact configured origins, with loopback aliases in non-production only.

    Browsers treat localhost, 127.0.0.1 and ::1 as distinct origins even though
    they refer to the same local machine. Accept those aliases only for the same
    scheme and port in local/test environments; production remains exact-match.
    """
    candidate = _origin_tuple(origin)
    if candidate is None:
        return False

    configured = {
        parsed
        for value in settings.allowed_origins
        if (parsed := _origin_tuple(value)) is not None
    }
    if candidate in configured:
        return True
    if settings.is_production:
        return False

    scheme, host, port = candidate
    if host not in _LOOPBACK_HOSTS:
        return False
    return any(
        allowed_scheme == scheme
        and allowed_port == port
        and allowed_host in _LOOPBACK_HOSTS
        for allowed_scheme, allowed_host, allowed_port in configured
    )


async def csrf_protect(request: Request) -> None:
    cookie_token = request.cookies.get("aquaspa_csrf", "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "csrf_failed", "message": "CSRF-проверка не пройдена"},
        )
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin):
        logger.warning(
            "csrf_origin_rejected origin=%r allowed_origins=%r",
            origin,
            settings.allowed_origins,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "origin_forbidden", "message": "Источник запроса не разрешён"},
        )


async def current_admin(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AdminUser:
    token = request.cookies.get("aquaspa_access")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "auth_required", "message": "Требуется вход в админ-панель"},
        )
    try:
        payload = decode_token(token, "access")
        session_id = str(payload["sid"])
        admin_id = int(payload["sub"])
    except (TokenError, TypeError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_session", "message": "Сессия недействительна"},
        ) from None

    admin_session = await session.get(AdminSession, session_id)
    if (
        admin_session is None
        or admin_session.revoked_at is not None
        or admin_session.expires_at <= datetime.now(UTC)
        or not hmac.compare_digest(
            admin_session.access_jti_hash, digest_jti(str(payload["jti"]))
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "session_expired", "message": "Сессия завершена"},
        )
    admin = await session.get(AdminUser, admin_id)
    if admin is None or not admin.is_active or admin.id != admin_session.admin_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "user_unavailable", "message": "Учётная запись недоступна"},
        )
    return admin


def require_role(*roles: str) -> Callable[..., Awaitable[AdminUser]]:
    async def dependency(
        admin: Annotated[AdminUser, Depends(current_admin)],
    ) -> AdminUser:
        if roles and admin.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "forbidden", "message": "Недостаточно прав"},
            )
        return admin

    return dependency


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def login_rate_key(request: Request) -> str:
    client_ip = request.client.host if request.client else "unknown"
    email = request.headers.get("X-Login-Email", "").strip().lower()
    email_digest = hashlib.sha256(email.encode("utf-8")).hexdigest()[:20]
    return f"{client_ip}:{email_digest}"


async def csrf_if_mutating(request: Request) -> None:
    """Validate double-submit CSRF only for state-changing HTTP methods."""
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        await csrf_protect(request)
