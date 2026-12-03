"""Argon2 admin authentication, lockout tracking, and rotated JWT sessions."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import delete, select

from app.config import settings
from app.database import immediate_session
from app.models import AdminLoginAttempt, AdminSession, AdminUser
from app.security.tokens import TokenError, create_token_pair, decode_token

password_hasher = PasswordHasher()
_DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(32))


class AuthenticationError(ValueError):
    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


def _identity_hash(email: str, client_ip: str) -> str:
    return hashlib.sha256(f"{email.lower()}|{client_ip}".encode("utf-8")).hexdigest()


async def login_admin(
    email: str,
    password: str,
    client_ip: str,
) -> tuple[AdminUser, dict[str, object]]:
    """Verify Argon2 credentials, persist failure counters, and create a session."""

    normalized_email = email.strip().lower()
    identity = _identity_hash(normalized_email, client_ip)
    now = datetime.now(UTC)
    failure: AuthenticationError | None = None
    result: tuple[AdminUser, dict[str, object]] | None = None

    async with immediate_session() as session:
        attempt = await session.get(AdminLoginAttempt, identity)
        if attempt and attempt.locked_until and attempt.locked_until > now:
            retry_minutes = max(
                1, int((attempt.locked_until - now).total_seconds() // 60) + 1
            )
            failure = AuthenticationError(
                f"Вход временно заблокирован. Повторите через {retry_minutes} мин.",
                429,
            )
        else:
            if attempt is None:
                attempt = AdminLoginAttempt(
                    identity_hash=identity,
                    failed_count=0,
                    window_started_at=now,
                    locked_until=None,
                )
                session.add(attempt)
            elif now - attempt.window_started_at > timedelta(minutes=15):
                attempt.failed_count = 0
                attempt.window_started_at = now
                attempt.locked_until = None

            admin = await session.scalar(
                select(AdminUser).where(AdminUser.email == normalized_email)
            )
            valid_password = False
            try:
                valid_password = password_hasher.verify(
                    admin.password_hash if admin else _DUMMY_PASSWORD_HASH,
                    password,
                )
            except (VerifyMismatchError, InvalidHashError):
                valid_password = False

            if admin is None or not valid_password or not admin.is_active:
                attempt.failed_count += 1
                if attempt.failed_count >= settings.login_lockout_threshold:
                    attempt.locked_until = now + timedelta(
                        minutes=settings.login_lockout_minutes
                    )
                    failure = AuthenticationError(
                        "Слишком много неудачных попыток. Вход временно заблокирован.",
                        429,
                    )
                else:
                    failure = AuthenticationError("Неверный email или пароль", 401)
            else:
                await session.execute(
                    delete(AdminLoginAttempt).where(
                        AdminLoginAttempt.identity_hash == identity
                    )
                )
                session_id = str(uuid4())
                pair = create_token_pair(admin.id, admin.role, session_id)
                session.add(
                    AdminSession(
                        session_id=session_id,
                        admin_id=admin.id,
                        access_jti_hash=str(pair["access_jti_hash"]),
                        refresh_jti_hash=str(pair["refresh_jti_hash"]),
                        expires_at=pair["expires_at"],
                        revoked_at=None,
                    )
                )
                admin.last_login_at = now
                result = (admin, pair)

    if failure is not None:
        raise failure
    if result is None:
        raise AuthenticationError("Не удалось создать сессию", 500)
    return result


async def rotate_refresh_session(refresh_token: str) -> tuple[AdminUser, dict[str, object]]:
    try:
        payload = decode_token(refresh_token, "refresh")
        session_id = str(payload["sid"])
        admin_id = int(payload["sub"])
    except (TokenError, KeyError, TypeError, ValueError):
        raise AuthenticationError("Refresh-токен недействителен", 401) from None

    async with immediate_session() as session:
        admin_session = await session.get(AdminSession, session_id)
        admin = await session.get(AdminUser, admin_id)
        now = datetime.now(UTC)
        token_jti = str(payload["jti"])
        import hmac

        if (
            admin_session is None
            or admin is None
            or not admin.is_active
            or admin_session.admin_id != admin_id
            or admin_session.revoked_at is not None
            or admin_session.expires_at <= now
            or not hmac.compare_digest(
                admin_session.refresh_jti_hash,
                hashlib.sha256(token_jti.encode("utf-8")).hexdigest(),
            )
        ):
            raise AuthenticationError("Refresh-сессия завершена", 401)

        pair = create_token_pair(admin.id, admin.role, session_id)
        admin_session.access_jti_hash = str(pair["access_jti_hash"])
        admin_session.refresh_jti_hash = str(pair["refresh_jti_hash"])
        admin_session.expires_at = pair["expires_at"]
        return admin, pair


async def revoke_admin_session(token: str | None) -> None:
    if not token:
        return
    payload = None
    for token_type in ("access", "refresh"):
        try:
            payload = decode_token(token, token_type)
            break
        except TokenError:
            continue
    if payload is None:
        return

    async with immediate_session() as session:
        admin_session = await session.get(AdminSession, str(payload["sid"]))
        if admin_session is not None and admin_session.revoked_at is None:
            admin_session.revoked_at = datetime.now(UTC)
