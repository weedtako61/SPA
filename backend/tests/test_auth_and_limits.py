"""Admin authentication, CSRF, role authorization and rate-limit integration tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from argon2 import PasswordHasher
from sqlalchemy import select

from app.database import SessionFactory
from app.models import AdminLoginAttempt, AdminUser, AdminSession
from app.services.auth import (
    AuthenticationError,
    login_admin,
    rotate_refresh_session,
)


async def create_owner() -> tuple[int, str]:
    email = "owner@example.com"
    password = "a-very-long-test-password-903!"
    async with SessionFactory() as session:
        admin = AdminUser(
            email=email,
            password_hash=PasswordHasher().hash(password),
            role="owner",
            is_active=True,
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        return admin.id, password


@pytest.mark.asyncio
async def test_argon2_login_and_refresh_rotation() -> None:
    admin_id, password = await create_owner()
    admin, pair = await login_admin("owner@example.com", password, "198.51.100.8")
    assert admin.id == admin_id
    assert pair["access_token"]
    assert pair["refresh_token"]

    refreshed_admin, rotated = await rotate_refresh_session(str(pair["refresh_token"]))
    assert refreshed_admin.id == admin_id
    assert rotated["refresh_token"] != pair["refresh_token"]

    with pytest.raises(AuthenticationError):
        await rotate_refresh_session(str(pair["refresh_token"]))

    async with SessionFactory() as session:
        rows = list((await session.scalars(select(AdminSession))).all())
        assert len(rows) == 1
        active_rows = [row for row in rows if row.revoked_at is None]
        assert active_rows
        assert active_rows[0].refresh_jti_hash == rotated["refresh_jti_hash"]


@pytest.mark.asyncio
async def test_login_lockout_is_persisted_by_email_and_ip() -> None:
    await create_owner()
    for _ in range(4):
        with pytest.raises(AuthenticationError) as error:
            await login_admin("owner@example.com", "wrong-password", "198.51.100.9")
        assert error.value.status_code == 401
    with pytest.raises(AuthenticationError) as locked:
        await login_admin("owner@example.com", "wrong-password", "198.51.100.9")
    assert locked.value.status_code == 429

    async with SessionFactory() as session:
        row = await session.scalar(select(AdminLoginAttempt))
        assert row is not None
        assert row.failed_count == 5
        assert row.locked_until is not None


@pytest.mark.asyncio
async def test_admin_routes_require_session_and_csrf(api_client: AsyncClient) -> None:
    unauthenticated = await api_client.get("/api/v1/admin/services")
    assert unauthenticated.status_code == 401

    csrf_response = await api_client.get("/api/v1/admin/auth/csrf")
    assert csrf_response.status_code == 200
    csrf_token = csrf_response.json()["csrf_token"]

    csrf_missing = await api_client.post(
        "/api/v1/admin/auth/login",
        json={"email": "owner@example.com", "password": "password"},
        headers={"X-Login-Email": "owner@example.com"},
    )
    assert csrf_missing.status_code == 403

    _, password = await create_owner()
    login_response = await api_client.post(
        "/api/v1/admin/auth/login",
        json={"email": "owner@example.com", "password": password},
        headers={
            "X-CSRF-Token": csrf_token,
            "X-Login-Email": "owner@example.com",
        },
    )
    assert login_response.status_code == 200

    me = await api_client.get("/api/v1/admin/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "owner"

    protected_mutation = await api_client.post(
        "/api/v1/admin/rooms",
        json={
            "name": "Тестовая комната",
            "zone_type": "spa_room",
            "temp_c": 35,
            "humidity_pct": 50,
            "capacity": 2,
            "is_active": True,
        },
    )
    assert protected_mutation.status_code == 403

    allowed_mutation = await api_client.post(
        "/api/v1/admin/rooms",
        json={
            "name": "Тестовая комната",
            "zone_type": "spa_room",
            "temp_c": 35,
            "humidity_pct": 50,
            "capacity": 2,
            "is_active": True,
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert allowed_mutation.status_code == 201

    logout = await api_client.post(
        "/api/v1/admin/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout.status_code == 200
    assert (await api_client.get("/api/v1/admin/services")).status_code == 401


@pytest.mark.asyncio
async def test_public_availability_rate_limit_is_enforced(api_client: AsyncClient) -> None:
    params = {
            "service_id": 999999,
            "date": (datetime.now(UTC).date() + timedelta(days=2)).isoformat(),
        }
    statuses = []
    for _ in range(61):
        response = await api_client.get("/api/v1/availability", params=params)
        statuses.append(response.status_code)
    assert statuses.count(429) >= 1


@pytest.mark.asyncio
async def test_manager_cannot_change_owner_only_salon_settings(
    api_client: AsyncClient,
) -> None:
    password = "a-manager-test-password-903!"
    async with SessionFactory() as session:
        manager = AdminUser(
            email="manager@example.com",
            password_hash=PasswordHasher().hash(password),
            role="manager",
            is_active=True,
        )
        session.add(manager)
        await session.commit()

    csrf_response = await api_client.get("/api/v1/admin/auth/csrf")
    csrf_token = csrf_response.json()["csrf_token"]
    login_response = await api_client.post(
        "/api/v1/admin/auth/login",
        json={"email": "manager@example.com", "password": password},
        headers={
            "X-CSRF-Token": csrf_token,
            "X-Login-Email": "manager@example.com",
        },
    )
    assert login_response.status_code == 200

    allowed_read = await api_client.get("/api/v1/admin/services")
    assert allowed_read.status_code == 200

    denied_write = await api_client.patch(
        "/api/v1/admin/settings",
        json={"auto_confirm": True},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert denied_write.status_code == 403


@pytest.mark.asyncio
async def test_security_headers_prevent_caching_and_referrer_leakage(
    api_client: AsyncClient,
) -> None:
    response = await api_client.get(
        "/api/v1/bookings/AQ-ABCDEF",
        params={"token": "x" * 64},
    )
    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.asyncio
async def test_empty_video_slots_are_hidden_unless_preview_is_requested(
    api_client: AsyncClient,
) -> None:
    public_slots = await api_client.get("/api/v1/promo-videos")
    assert public_slots.status_code == 200
    assert public_slots.json() == []

    preview_slots = await api_client.get(
        "/api/v1/promo-videos",
        params={"preview": "true"},
    )
    assert preview_slots.status_code == 200
    assert len(preview_slots.json()) == 4
    assert all(item["video_url"] is None for item in preview_slots.json())
    assert all(item["is_active"] is False for item in preview_slots.json())


def test_local_csrf_origin_accepts_loopback_aliases_only_on_configured_ports() -> None:
    from app.security.dependencies import is_allowed_origin

    assert is_allowed_origin("http://localhost:5173")
    assert is_allowed_origin("http://127.0.0.1:5173")
    assert is_allowed_origin("http://[::1]:5173")
    assert is_allowed_origin("http://127.0.0.1:5174")
    assert not is_allowed_origin("http://127.0.0.1:5175")
    assert not is_allowed_origin("http://attacker.localhost:5173")
    assert not is_allowed_origin("https://127.0.0.1:5173")


@pytest.mark.asyncio
async def test_admin_login_accepts_loopback_alias_origin(api_client: AsyncClient) -> None:
    _, password = await create_owner()
    csrf_response = await api_client.get("/api/v1/admin/auth/csrf")
    csrf_token = csrf_response.json()["csrf_token"]

    response = await api_client.post(
        "/api/v1/admin/auth/login",
        json={"email": "owner@example.com", "password": password},
        headers={
            "Origin": "http://127.0.0.1:5173",
            "X-CSRF-Token": csrf_token,
            "X-Login-Email": "owner@example.com",
        },
    )

    assert response.status_code == 200
    assert response.json()["admin"]["email"] == "owner@example.com"


@pytest.mark.asyncio
async def test_admin_login_rejects_untrusted_origin(api_client: AsyncClient) -> None:
    _, password = await create_owner()
    csrf_response = await api_client.get("/api/v1/admin/auth/csrf")
    csrf_token = csrf_response.json()["csrf_token"]

    response = await api_client.post(
        "/api/v1/admin/auth/login",
        json={"email": "owner@example.com", "password": password},
        headers={
            "Origin": "https://attacker.example",
            "X-CSRF-Token": csrf_token,
            "X-Login-Email": "owner@example.com",
        },
    )

    assert response.status_code == 403
    assert response.json()["code"] == "origin_forbidden"


def test_guest_phone_validation_uses_salon_default_region(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings
    from app.schemas.api import BookingCreate, WaitlistCreate

    monkeypatch.setattr(settings, "phone_default_region", "VN")
    booking = BookingCreate(
        service_id=1,
        start_at=datetime.now(UTC),
        guest_name="Nguyen Van A",
        guest_phone="0912345678",
        contraindications_ack=True,
        personal_data_consent=True,
    )
    waitlist = WaitlistCreate(
        service_id=1,
        desired_date=(datetime.now(UTC) + timedelta(days=2)).date(),
        time_from=datetime.strptime("10:00", "%H:%M").time(),
        time_to=datetime.strptime("11:00", "%H:%M").time(),
        guest_name="Nguyen Van A",
        guest_phone="0912345678",
        personal_data_consent=True,
    )

    assert booking.guest_phone == "+84912345678"
    assert waitlist.guest_phone == "+84912345678"
