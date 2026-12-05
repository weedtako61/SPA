"""Integration tests for the content-management and media-library API."""

from __future__ import annotations

import io
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import settings
from argon2 import PasswordHasher

from app.database import SessionFactory
from app.models import AdminUser, Master, Room, Waitlist
from app.services.uploads import media_root


async def login_owner(client: AsyncClient) -> str:
    password = "a-content-manager-test-password-903!"
    async with SessionFactory() as session:
        session.add(
            AdminUser(
                email="content-owner@example.com",
                password_hash=PasswordHasher().hash(password),
                role="owner",
                is_active=True,
            )
        )
        await session.commit()

    csrf_response = await client.get("/api/v1/admin/auth/csrf")
    assert csrf_response.status_code == 200
    csrf = csrf_response.json()["csrf_token"]
    response = await client.post(
        "/api/v1/admin/auth/login",
        json={"email": "content-owner@example.com", "password": password},
        headers={"X-CSRF-Token": csrf, "X-Login-Email": "content-owner@example.com"},
    )
    assert response.status_code == 200
    return csrf


@pytest.mark.asyncio
async def test_categories_are_manageable_and_publicly_listed(api_client: AsyncClient) -> None:
    csrf = await login_owner(api_client)
    payload = {
        "slug": "rituals-test",
        "title": "Тестовые ритуалы",
        "description": "Проверка управления разделами из админки",
        "sort_order": 95,
        "is_active": True,
    }
    created = await api_client.post(
        "/api/v1/admin/categories",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201
    category_id = created.json()["id"]

    public_categories = await api_client.get("/api/v1/categories")
    assert public_categories.status_code == 200
    assert any(item["slug"] == "rituals-test" for item in public_categories.json())

    updated = {**payload, "title": "Обновлённые ритуалы", "sort_order": 96}
    response = await api_client.patch(
        f"/api/v1/admin/categories/{category_id}",
        json=updated,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Обновлённые ритуалы"

    hidden = await api_client.delete(
        f"/api/v1/admin/categories/{category_id}",
        headers={"X-CSRF-Token": csrf},
    )
    assert hidden.status_code == 200
    public_after_hide = await api_client.get("/api/v1/categories")
    assert all(item["id"] != category_id for item in public_after_hide.json())


@pytest.mark.asyncio
async def test_media_upload_attaches_to_service_and_is_guarded_from_deletion(
    api_client: AsyncClient,
) -> None:
    csrf = await login_owner(api_client)
    async with SessionFactory() as session:
        room_id = await session.scalar(
            select(Room.id).where(Room.is_active.is_(True)).order_by(Room.id)
        )
    assert room_id is not None
    png_payload = b"\x89PNG\r\n\x1a\n" + b"test-image-payload" * 10
    upload = await api_client.post(
        "/api/v1/admin/media/upload?kind=image&alt_text=Test%20ritual",
        files={"file": ("ritual.png", io.BytesIO(png_payload), "image/png")},
        headers={"X-CSRF-Token": csrf},
    )
    assert upload.status_code == 201
    asset = upload.json()
    assert asset["media_type"] == "image"
    assert asset["url"].startswith("/media/")
    storage_key = asset["url"].removeprefix("/media/")
    assert Path(media_root(), storage_key).is_file()

    service = await api_client.post(
        "/api/v1/admin/services",
        json={
            "category_id": 1,
            "slug": "media-library-test-service",
            "title": "Тестовая услуга с фотографией",
            "short_desc": "Медиа-контент привязан из библиотеки",
            "description": "Проверяем загрузку файлов через административный интерфейс.",
            "duration_min": 45,
            "buffer_min": 10,
            "price_minor": 125000,
            "requires_master": False,
            "min_lead_minutes": 30,
            "is_featured": False,
            "is_active": True,
            "sort_order": 999,
            "room_ids": [room_id],
            "master_ids": [],
            "addon_ids": [],
            "media_ids": [asset["id"]],
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert service.status_code == 201
    assert service.json()["media"][0]["id"] == asset["id"]

    public_services = await api_client.get("/api/v1/services")
    public_service = next(
        item for item in public_services.json()["items"]
        if item["slug"] == "media-library-test-service"
    )
    assert public_service["media"][0]["url"] == asset["url"]


    duplicate_service = await api_client.post(
        "/api/v1/admin/services",
        json={
            "category_id": 1,
            "slug": "media-library-test-service",
            "title": "Повторный slug",
            "short_desc": "Дубликат",
            "description": "Проверка конфликтов уникальности",
            "duration_min": 45,
            "buffer_min": 10,
            "price_minor": 125000,
            "requires_master": False,
            "min_lead_minutes": 30,
            "is_featured": False,
            "is_active": True,
            "sort_order": 1000,
            "room_ids": [room_id],
            "master_ids": [],
            "addon_ids": [],
            "media_ids": [],
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert duplicate_service.status_code == 409
    assert duplicate_service.json()["code"] == "resource_conflict"

    rejected_delete = await api_client.delete(
        f"/api/v1/admin/media/{asset['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert rejected_delete.status_code == 409
    assert rejected_delete.json()["code"] == "media_in_use"


@pytest.mark.asyncio
async def test_new_service_requires_resources_and_returns_available_slots(
    api_client: AsyncClient,
) -> None:
    csrf = await login_owner(api_client)
    async with SessionFactory() as session:
        room_id = await session.scalar(
            select(Room.id).where(Room.is_active.is_(True)).order_by(Room.id)
        )
        master_ids = list(
            (
                await session.scalars(
                    select(Master.id).where(Master.is_active.is_(True)).order_by(Master.id)
                )
            ).all()
        )
    assert room_id is not None and len(master_ids) >= 2

    payload = {
        "category_id": 1,
        "slug": "new-bookable-service-test",
        "title": "Новая услуга с расписанием",
        "short_desc": "Проверка назначения ресурсов",
        "description": "Созданная в админке услуга должна получать реальные свободные слоты.",
        "duration_min": 45,
        "buffer_min": 10,
        "price_minor": 125000,
        "requires_master": True,
        "min_lead_minutes": 30,
        "is_featured": False,
        "is_active": True,
        "sort_order": 999,
        "room_ids": [],
        "master_ids": [],
        "addon_ids": [],
        "media_ids": [],
    }

    missing_room = await api_client.post(
        "/api/v1/admin/services",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert missing_room.status_code == 422
    assert missing_room.json()["detail"]["code"] == "service_room_required"

    missing_master = await api_client.post(
        "/api/v1/admin/services",
        json={**payload, "room_ids": [room_id]},
        headers={"X-CSRF-Token": csrf},
    )
    assert missing_master.status_code == 422
    assert missing_master.json()["detail"]["code"] == "service_master_required"

    created = await api_client.post(
        "/api/v1/admin/services",
        json={**payload, "room_ids": [room_id], "master_ids": [master_ids[0]]},
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201
    service = created.json()
    assert service["room_ids"] == [room_id]
    assert service["master_ids"] == [master_ids[0]]

    updated = await api_client.patch(
        f"/api/v1/admin/services/{service['id']}",
        json={**payload, "room_ids": [room_id], "master_ids": [master_ids[1]]},
        headers={"X-CSRF-Token": csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["master_ids"] == [master_ids[1]]

    desired_date = (
        datetime.now(ZoneInfo(settings.salon_timezone)).date() + timedelta(days=3)
    ).isoformat()
    availability = await api_client.get(
        "/api/v1/availability",
        params={"service_id": service["id"], "date": desired_date},
    )
    assert availability.status_code == 200
    assert availability.json()["slots"]

    hidden = await api_client.delete(
        f"/api/v1/admin/services/{service['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert hidden.status_code == 200
    hidden_list = await api_client.get("/api/v1/admin/services?is_active=false")
    active_list = await api_client.get("/api/v1/admin/services?is_active=true")
    assert any(item["id"] == service["id"] for item in hidden_list.json()["items"])
    assert all(item["id"] != service["id"] for item in active_list.json()["items"])

    restored = await api_client.patch(
        f"/api/v1/admin/services/{service['id']}",
        json={**payload, "room_ids": [room_id], "master_ids": [master_ids[1]]},
        headers={"X-CSRF-Token": csrf},
    )
    assert restored.status_code == 200
    assert restored.json()["id"] == service["id"]
    assert restored.json()["is_active"] is True


@pytest.mark.asyncio
async def test_waitlist_requires_and_records_personal_data_consent(
    api_client: AsyncClient,
) -> None:
    desired_date = (
        datetime.now(ZoneInfo(settings.salon_timezone)).date() + timedelta(days=2)
    ).isoformat()
    payload = {
        "service_id": 1,
        "master_id": None,
        "desired_date": desired_date,
        "time_from": "10:00",
        "time_to": "22:00",
        "guest_name": "Тест согласия",
        "guest_phone": "+79991234567",
        "guest_email": None,
        "honeypot": "",
    }

    missing_consent = await api_client.post("/api/v1/waitlist", json=payload)
    assert missing_consent.status_code == 422

    denied = await api_client.post(
        "/api/v1/waitlist",
        json={**payload, "personal_data_consent": False},
    )
    assert denied.status_code == 422

    accepted = await api_client.post(
        "/api/v1/waitlist",
        json={**payload, "personal_data_consent": True},
    )
    assert accepted.status_code == 201

    async with SessionFactory() as session:
        entry = await session.scalar(
            select(Waitlist).where(Waitlist.guest_name == "Тест согласия")
        )
        assert entry is not None
        assert entry.personal_data_consent is True
        assert entry.consent_at is not None
        assert entry.policy_version == settings.policy_version
