"""Admin login, CSRF bootstrap, refresh rotation, logout and current identity."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.config import settings
from app.models import AdminUser
from app.schemas.api import AdminLoginRequest, AdminRead
from app.security.dependencies import (
    csrf_if_mutating,
    login_rate_key,
    new_csrf_token,
    require_role,
)
from app.security.rate_limit import limiter
from app.security.tokens import clear_auth_cookies, set_auth_cookies
from app.services.auth import (
    AuthenticationError,
    login_admin,
    revoke_admin_session,
    rotate_refresh_session,
)

router = APIRouter(
    prefix="/admin/auth",
    tags=["admin-auth"],
    dependencies=[Depends(csrf_if_mutating)],
)


@router.get("/csrf")
async def csrf_bootstrap(response: Response) -> dict[str, str]:
    """Issue an anti-CSRF double-submit cookie before the first mutation."""

    token = new_csrf_token()
    response.set_cookie(
        "aquaspa_csrf",
        token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/api/v1/admin",
        max_age=8 * 60 * 60,
    )
    return {"csrf_token": token}


@router.post("/login")
@limiter.limit("5/minute", key_func=login_rate_key)
async def login(
    request: Request,
    response: Response,
    payload: AdminLoginRequest,
    login_email: Annotated[str, __import__("fastapi").Header(alias="X-Login-Email")],
) -> dict[str, object]:
    """Authenticate by normalized email and set HttpOnly access/refresh cookies."""

    if login_email.strip().lower() != str(payload.email).lower():
        raise HTTPException(
            status_code=400,
            detail={"code": "login_key_mismatch", "message": "Заголовок X-Login-Email не совпадает с email"},
        )
    client_ip = request.client.host if request.client else "unknown"
    try:
        admin, pair = await login_admin(str(payload.email), payload.password, client_ip)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": "login_failed", "message": str(exc)},
        ) from exc
    set_auth_cookies(response, pair)
    return {
        "admin": {"id": admin.id, "email": admin.email, "role": admin.role},
        "access_expires_in": settings.access_token_minutes * 60,
    }


@router.post("/refresh")
async def refresh(request: Request, response: Response) -> dict[str, object]:
    refresh_token = request.cookies.get("aquaspa_refresh")
    if not refresh_token:
        raise HTTPException(
            status_code=401,
            detail={"code": "refresh_missing", "message": "Refresh-сессия отсутствует"},
        )
    try:
        admin, pair = await rotate_refresh_session(refresh_token)
    except AuthenticationError as exc:
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": "refresh_failed", "message": str(exc)},
        ) from exc
    set_auth_cookies(response, pair)
    return {
        "admin": {"id": admin.id, "email": admin.email, "role": admin.role},
        "access_expires_in": settings.access_token_minutes * 60,
    }


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict[str, str]:
    token = request.cookies.get("aquaspa_refresh") or request.cookies.get("aquaspa_access")
    await revoke_admin_session(token)
    clear_auth_cookies(response)
    return {"status": "ok", "message": "Сессия завершена"}


@router.get("/me", response_model=AdminRead)
async def me(
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
) -> dict[str, object]:
    return {"id": admin.id, "email": admin.email, "role": admin.role}
