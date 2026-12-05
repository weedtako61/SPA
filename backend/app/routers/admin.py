"""Role-protected AQUASPA administration: resources, calendar, bookings and settings."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import Column, Table, delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session, immediate_session
from app.models import (
    Addon,
    AdminUser,
    AuditLog,
    Booking,
    BookingAddon,
    Master,
    MasterSchedule,
    MediaAsset,
    PromoVideo,
    Room,
    SalonSettings,
    Service,
    ServiceCategory,
    TimeBlock,
    Waitlist,
    master_services,
    service_addons,
    service_media,
    service_rooms,
)
from app.schemas.api import (
    AddonWrite,
    BookingStatusPatch,
    CategoryWrite,
    MediaAssetPatch,
    MasterWrite,
    PromoVideoPatch,
    RoomWrite,
    SalonSettingsPatch,
    ScheduleWrite,
    ServiceWrite,
    TimeBlockWrite,
    WaitlistStatusPatch,
)
from app.security.dependencies import csrf_if_mutating, require_role
from app.security.pii import mask_email, mask_phone
from app.services.bookings import BookingError, transition_booking_status
from app.services.uploads import UploadError, media_root, remove_media, save_upload
from app.services.waitlist import notify_waitlist_for_open_slot

logger = logging.getLogger("aquaspa.admin")

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[
        Depends(csrf_if_mutating),
        Depends(require_role("owner", "manager")),
    ],
)

VIDEO_SLOTS = {"hero_ambient", "reel_banya", "reel_hammam", "reel_thermal"}


def _audit(
    session: AsyncSession,
    admin: AdminUser,
    action: str,
    entity: str,
    entity_id: int | str | None,
) -> None:
    session.add(
        AuditLog(
            admin_id=admin.id,
            action=action,
            entity=entity,
            entity_id=str(entity_id) if entity_id is not None else None,
        )
    )


async def _replace_links(
    session: AsyncSession,
    table: Table,
    left_column: Column,
    left_id: int,
    right_column: Column,
    right_ids: list[int],
) -> None:
    await session.execute(delete(table).where(left_column == left_id))
    for right_id in sorted(set(right_ids)):
        await session.execute(
            insert(table).values({left_column.name: left_id, right_column.name: right_id})
        )


async def _replace_service_media(
    session: AsyncSession,
    service_id: int,
    media_ids: list[int],
) -> None:
    await session.execute(delete(service_media).where(service_media.c.service_id == service_id))
    for position, media_id in enumerate(dict.fromkeys(media_ids)):
        await session.execute(
            insert(service_media).values(
                service_id=service_id, media_id=media_id, sort_order=position
            )
        )


def _media_dict(asset: MediaAsset, sort_order: int = 0) -> dict[str, object]:
    return {
        "id": asset.id,
        "url": f"/media/{asset.storage_key}",
        "media_type": asset.media_type,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "alt_text": asset.alt_text,
        "sort_order": sort_order,
    }


async def _service_dict(session: AsyncSession, service: Service) -> dict[str, object]:
    room_ids = list(
        (
            await session.scalars(
                select(service_rooms.c.room_id).where(
                    service_rooms.c.service_id == service.id
                )
            )
        ).all()
    )
    addon_ids = list(
        (
            await session.scalars(
                select(service_addons.c.addon_id).where(
                    service_addons.c.service_id == service.id
                )
            )
        ).all()
    )
    master_ids = list(
        (
            await session.scalars(
                select(master_services.c.master_id).where(
                    master_services.c.service_id == service.id
                )
            )
        ).all()
    )
    media_rows = (
        await session.execute(
            select(MediaAsset, service_media.c.sort_order)
            .join(service_media, service_media.c.media_id == MediaAsset.id)
            .where(service_media.c.service_id == service.id)
            .order_by(service_media.c.sort_order, MediaAsset.id)
        )
    ).all()
    return {
        "id": service.id,
        "category_id": service.category_id,
        "slug": service.slug,
        "title": service.title,
        "short_desc": service.short_desc,
        "description": service.description,
        "duration_min": service.duration_min,
        "buffer_min": service.buffer_min,
        "price_minor": service.price_minor,
        "requires_master": service.requires_master,
        "min_lead_minutes": service.min_lead_minutes,
        "is_featured": service.is_featured,
        "is_active": service.is_active,
        "sort_order": service.sort_order,
        "room_ids": room_ids,
        "master_ids": master_ids,
        "addon_ids": addon_ids,
        "media_ids": [asset.id for asset, _ in media_rows],
        "media": [_media_dict(asset, order) for asset, order in media_rows],
    }


def _pagination(
    page: int, page_size: int, total: int, items: list[dict[str, object]]
) -> dict[str, object]:
    return {"items": items, "page": page, "page_size": page_size, "total": total}


async def _validate_service_relations(
    session: AsyncSession, payload: ServiceWrite
) -> None:
    if await session.get(ServiceCategory, payload.category_id) is None:
        raise HTTPException(
            status_code=422,
            detail={"code": "category_not_found", "message": "Категория не найдена"},
        )
    if payload.is_active and not payload.room_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "service_room_required",
                "message": "Для публикации услуги назначьте хотя бы одно активное помещение — без него нельзя рассчитать свободные слоты",
            },
        )
    active_room_found = False
    for room_id in set(payload.room_ids):
        room = await session.get(Room, room_id)
        if room is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "room_not_found", "message": f"Помещение {room_id} не найдено"},
            )
        active_room_found = active_room_found or room.is_active
    if payload.is_active and not active_room_found:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "service_active_room_required",
                "message": "Для публикации услуги выберите хотя бы одно включённое помещение",
            },
        )
    if payload.requires_master and payload.is_active and not payload.master_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "service_master_required",
                "message": "Услуга требует мастера. Назначьте хотя бы одного мастера с рабочим графиком",
            },
        )
    for master_id in set(payload.master_ids):
        master = await session.get(Master, master_id)
        if master is None or (payload.requires_master and payload.is_active and not master.is_active):
            raise HTTPException(
                status_code=422,
                detail={"code": "master_not_available", "message": f"Мастер {master_id} не найден или неактивен"},
            )
    for addon_id in payload.addon_ids:
        if await session.get(Addon, addon_id) is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "addon_not_found", "message": f"Дополнение {addon_id} не найдено"},
            )
    for media_id in payload.media_ids:
        if await session.get(MediaAsset, media_id) is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "media_not_found", "message": f"Медиафайл {media_id} не найден"},
            )


@router.get("/dashboard")
async def admin_dashboard(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    """Compact operational overview for the admin landing page."""
    salon = await session.get(SalonSettings, 1)
    zone = ZoneInfo(salon.salon_timezone if salon else settings.salon_timezone)
    now_local = datetime.now(zone)
    today_start = datetime.combine(now_local.date(), time.min, zone).astimezone(UTC)
    tomorrow_start = datetime.combine(
        now_local.date() + timedelta(days=1), time.min, zone
    ).astimezone(UTC)
    now_utc = datetime.now(UTC)

    async def count(statement: object) -> int:
        return int(await session.scalar(statement) or 0)  # type: ignore[arg-type]

    today_bookings = await count(
        select(func.count(Booking.id)).where(
            Booking.start_at >= today_start, Booking.start_at < tomorrow_start
        )
    )
    pending_bookings = await count(
        select(func.count(Booking.id)).where(Booking.status == "pending")
    )
    upcoming_bookings = await count(
        select(func.count(Booking.id)).where(
            Booking.status.in_(("pending", "confirmed")), Booking.start_at >= now_utc
        )
    )
    active_services = await count(
        select(func.count(Service.id)).where(Service.is_active.is_(True))
    )
    active_categories = await count(
        select(func.count(ServiceCategory.id)).where(ServiceCategory.is_active.is_(True))
    )
    waiting_guests = await count(
        select(func.count(Waitlist.id)).where(Waitlist.status == "waiting")
    )
    recent = await session.execute(
        select(Booking, Service.title)
        .join(Service, Service.id == Booking.service_id)
        .order_by(Booking.created_at.desc())
        .limit(6)
    )
    recent_bookings = [
        {
            "id": booking.id,
            "code": booking.code,
            "service_title": service_title,
            "guest_name": booking.guest_name,
            "guest_phone": mask_phone(booking.guest_phone),
            "start_at": booking.start_at,
            "status": booking.status,
            "price_minor": booking.price_minor,
        }
        for booking, service_title in recent.all()
    ]
    return {
        "today_bookings": today_bookings,
        "pending_bookings": pending_bookings,
        "upcoming_bookings": upcoming_bookings,
        "active_services": active_services,
        "active_categories": active_categories,
        "waiting_guests": waiting_guests,
        "recent_bookings": recent_bookings,
        "salon_timezone": zone.key,
    }


@router.get("/categories")
async def admin_categories(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, object]]:
    rows = list((await session.scalars(
        select(ServiceCategory).order_by(ServiceCategory.sort_order, ServiceCategory.id)
    )).all())
    return [
        {
            "id": row.id, "slug": row.slug, "title": row.title,
            "description": row.description, "sort_order": row.sort_order,
            "is_active": row.is_active,
            "services_count": int(await session.scalar(
                select(func.count(Service.id)).where(Service.category_id == row.id)
            ) or 0),
        }
        for row in rows
    ]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    existing = await session.scalar(
        select(ServiceCategory).where(ServiceCategory.slug == payload.slug)
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail={"code": "category_slug_exists", "message": "Раздел с таким адресом уже существует"},
        )
    row = ServiceCategory(**payload.model_dump())
    session.add(row)
    await session.flush()
    _audit(session, admin, "create", "service_category", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump(), "services_count": 0}


@router.patch("/categories/{category_id}")
async def update_category(
    category_id: int,
    payload: CategoryWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(ServiceCategory, category_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Раздел не найден"})
    duplicate = await session.scalar(
        select(ServiceCategory).where(
            ServiceCategory.slug == payload.slug, ServiceCategory.id != category_id
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail={"code": "category_slug_exists", "message": "Раздел с таким адресом уже существует"},
        )
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    _audit(session, admin, "update", "service_category", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.delete("/categories/{category_id}")
async def deactivate_category(
    category_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(ServiceCategory, category_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Раздел не найден"})
    row.is_active = False
    _audit(session, admin, "deactivate", "service_category", row.id)
    await session.commit()
    return {"status": "ok"}


@router.get("/media")
async def admin_media(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=60, ge=1, le=100),
    media_type: Literal["image", "video"] | None = None,
) -> dict[str, object]:
    statement = select(MediaAsset)
    count_statement = select(func.count(MediaAsset.id))
    if media_type:
        statement = statement.where(MediaAsset.media_type == media_type)
        count_statement = count_statement.where(MediaAsset.media_type == media_type)
    total = int(await session.scalar(count_statement) or 0)
    rows = list((await session.scalars(
        statement.order_by(MediaAsset.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = []
    for asset in rows:
        usage_count = int(await session.scalar(
            select(func.count(service_media.c.service_id)).where(
                service_media.c.media_id == asset.id
            )
        ) or 0)
        items.append({**_media_dict(asset), "original_name": asset.original_name,
                      "created_at": asset.created_at, "usage_count": usage_count})
    return _pagination(page, page_size, total, items)


@router.post("/media/upload", status_code=status.HTTP_201_CREATED)
async def upload_media_asset(
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    file: UploadFile = File(...),
    kind: Literal["image", "video"] = Query(...),
    alt_text: str = Query(default="", max_length=255),
) -> dict[str, object]:
    try:
        storage_key = await save_upload(file, kind)
    except UploadError as exc:
        raise HTTPException(status_code=415, detail={"code": "upload_rejected", "message": str(exc)}) from exc
    extension = Path(storage_key).suffix.lower()
    mime_types = {
        ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
        ".mp4": "video/mp4", ".webm": "video/webm",
    }
    original_name = Path(file.filename or "upload").name.replace("\\", "_")[:255]
    size_bytes = (media_root() / storage_key).stat().st_size
    asset = MediaAsset(
        storage_key=storage_key,
        original_name=original_name,
        media_type=kind,
        mime_type=mime_types[extension],
        size_bytes=size_bytes,
        alt_text=alt_text.strip(),
        uploaded_by=admin.id,
    )
    session.add(asset)
    try:
        await session.flush()
        _audit(session, admin, "upload", "media_asset", asset.id)
        await session.commit()
        await session.refresh(asset)
    except Exception:
        await session.rollback()
        await remove_media(storage_key)
        raise
    return {**_media_dict(asset), "original_name": asset.original_name,
            "created_at": asset.created_at, "usage_count": 0}


@router.patch("/media/{media_id}")
async def patch_media_asset(
    media_id: int,
    payload: MediaAssetPatch,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    asset = await session.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Медиафайл не найден"})
    asset.alt_text = payload.alt_text
    _audit(session, admin, "update", "media_asset", asset.id)
    await session.commit()
    return _media_dict(asset)


@router.delete("/media/{media_id}")
async def delete_media_asset(
    media_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    asset = await session.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Медиафайл не найден"})
    usage_count = int(await session.scalar(
        select(func.count(service_media.c.service_id)).where(
            service_media.c.media_id == asset.id
        )
    ) or 0)
    if usage_count:
        raise HTTPException(
            status_code=409,
            detail={"code": "media_in_use", "message": "Сначала удалите файл из карточек услуг"},
        )
    storage_key = asset.storage_key
    _audit(session, admin, "delete", "media_asset", asset.id)
    await session.delete(asset)
    await session.commit()
    await remove_media(storage_key)
    return {"status": "ok"}


@router.get("/services")
async def admin_services(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    is_active: bool | None = Query(default=None),
) -> dict[str, object]:
    statement = select(Service)
    count_statement = select(func.count(Service.id))
    if is_active is not None:
        statement = statement.where(Service.is_active.is_(is_active))
        count_statement = count_statement.where(Service.is_active.is_(is_active))
    total = int(await session.scalar(count_statement) or 0)
    rows = list(
        (
            await session.scalars(
                statement
                .order_by(Service.sort_order, Service.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    items = [await _service_dict(session, row) for row in rows]
    return _pagination(page, page_size, total, items)


@router.post("/services", status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: ServiceWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await _validate_service_relations(session, payload)
    values = payload.model_dump(exclude={"room_ids", "master_ids", "addon_ids", "media_ids"})
    service = Service(**values)
    session.add(service)
    await session.flush()
    await _replace_links(
        session, service_rooms, service_rooms.c.service_id, service.id,
        service_rooms.c.room_id, payload.room_ids,
    )
    await _replace_links(
        session, master_services, master_services.c.service_id, service.id,
        master_services.c.master_id, payload.master_ids,
    )
    await _replace_links(
        session, service_addons, service_addons.c.service_id, service.id,
        service_addons.c.addon_id, payload.addon_ids,
    )
    await _replace_service_media(session, service.id, payload.media_ids)
    _audit(session, admin, "create", "service", service.id)
    await session.commit()
    await session.refresh(service)
    return await _service_dict(session, service)


@router.patch("/services/{service_id}")
async def update_service(
    service_id: int,
    payload: ServiceWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    service = await session.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Услуга не найдена"})
    await _validate_service_relations(session, payload)
    values = payload.model_dump(exclude={"room_ids", "master_ids", "addon_ids", "media_ids"})
    for key, value in values.items():
        setattr(service, key, value)
    await _replace_links(
        session, service_rooms, service_rooms.c.service_id, service.id,
        service_rooms.c.room_id, payload.room_ids,
    )
    await _replace_links(
        session, master_services, master_services.c.service_id, service.id,
        master_services.c.master_id, payload.master_ids,
    )
    await _replace_links(
        session, service_addons, service_addons.c.service_id, service.id,
        service_addons.c.addon_id, payload.addon_ids,
    )
    await _replace_service_media(session, service.id, payload.media_ids)
    _audit(session, admin, "update", "service", service.id)
    await session.commit()
    await session.refresh(service)
    return await _service_dict(session, service)


@router.delete("/services/{service_id}")
async def deactivate_service(
    service_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    service = await session.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Услуга не найдена"})
    service.is_active = False
    _audit(session, admin, "deactivate", "service", service.id)
    await session.commit()
    return {"status": "ok"}


@router.get("/rooms")
async def admin_rooms(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    total = int(await session.scalar(select(func.count(Room.id))) or 0)
    rows = list((await session.scalars(
        select(Room).order_by(Room.id).offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "name": row.name, "zone_type": row.zone_type,
         "temp_c": row.temp_c, "humidity_pct": row.humidity_pct,
         "capacity": row.capacity, "is_active": row.is_active}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)


@router.post("/rooms", status_code=status.HTTP_201_CREATED)
async def create_room(
    payload: RoomWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = Room(**payload.model_dump())
    session.add(row)
    await session.flush()
    _audit(session, admin, "create", "room", row.id)
    await session.commit()
    await session.refresh(row)
    return {"id": row.id, **payload.model_dump()}


@router.patch("/rooms/{room_id}")
async def update_room(
    room_id: int,
    payload: RoomWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(Room, room_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Помещение не найдено"})
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    _audit(session, admin, "update", "room", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.delete("/rooms/{room_id}")
async def deactivate_room(
    room_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(Room, room_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Помещение не найдено"})
    row.is_active = False
    _audit(session, admin, "deactivate", "room", row.id)
    await session.commit()
    return {"status": "ok"}


@router.get("/addons")
async def admin_addons(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    total = int(await session.scalar(select(func.count(Addon.id))) or 0)
    rows = list((await session.scalars(
        select(Addon).order_by(Addon.id).offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "title": row.title, "price_minor": row.price_minor,
         "extra_duration_min": row.extra_duration_min, "is_active": row.is_active}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)


@router.post("/addons", status_code=status.HTTP_201_CREATED)
async def create_addon(
    payload: AddonWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = Addon(**payload.model_dump())
    session.add(row)
    await session.flush()
    _audit(session, admin, "create", "addon", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.patch("/addons/{addon_id}")
async def update_addon(
    addon_id: int,
    payload: AddonWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(Addon, addon_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Дополнение не найдено"})
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    _audit(session, admin, "update", "addon", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.delete("/addons/{addon_id}")
async def deactivate_addon(
    addon_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(Addon, addon_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Дополнение не найдено"})
    row.is_active = False
    _audit(session, admin, "deactivate", "addon", row.id)
    await session.commit()
    return {"status": "ok"}


@router.get("/masters")
async def admin_masters(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    total = int(await session.scalar(select(func.count(Master.id))) or 0)
    rows = list((await session.scalars(
        select(Master).order_by(Master.id).offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = []
    for row in rows:
        service_ids = list((await session.scalars(
            select(master_services.c.service_id).where(master_services.c.master_id == row.id)
        )).all())
        items.append({
            "id": row.id, "full_name": row.full_name, "specialty": row.specialty,
            "experience_years": row.experience_years, "bio": row.bio,
            "avatar_url": row.avatar_url, "is_active": row.is_active,
            "service_ids": service_ids,
        })
    return _pagination(page, page_size, total, items)


async def _validate_master_services(
    session: AsyncSession,
    payload: MasterWrite,
) -> None:
    for service_id in payload.service_ids:
        service = await session.get(Service, service_id)
        if service is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "service_not_found", "message": f"Услуга {service_id} не найдена"},
            )


@router.post("/masters", status_code=status.HTTP_201_CREATED)
async def create_master(
    payload: MasterWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await _validate_master_services(session, payload)
    values = payload.model_dump(exclude={"service_ids"})
    row = Master(**values)
    session.add(row)
    await session.flush()
    await _replace_links(
        session, master_services, master_services.c.master_id, row.id,
        master_services.c.service_id, payload.service_ids,
    )
    _audit(session, admin, "create", "master", row.id)
    await session.commit()
    return {"id": row.id, **values, "service_ids": payload.service_ids}


@router.patch("/masters/{master_id}")
async def update_master(
    master_id: int,
    payload: MasterWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(Master, master_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Мастер не найден"})
    await _validate_master_services(session, payload)
    values = payload.model_dump(exclude={"service_ids"})
    for key, value in values.items():
        setattr(row, key, value)
    await _replace_links(
        session, master_services, master_services.c.master_id, row.id,
        master_services.c.service_id, payload.service_ids,
    )
    _audit(session, admin, "update", "master", row.id)
    await session.commit()
    return {"id": row.id, **values, "service_ids": payload.service_ids}


@router.delete("/masters/{master_id}")
async def deactivate_master(
    master_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(Master, master_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Мастер не найден"})
    row.is_active = False
    _audit(session, admin, "deactivate", "master", row.id)
    await session.commit()
    return {"status": "ok"}


@router.get("/schedules")
async def admin_schedules(
    session: Annotated[AsyncSession, Depends(get_session)],
    master_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    statement = select(MasterSchedule)
    count_statement = select(func.count(MasterSchedule.id))
    if master_id is not None:
        statement = statement.where(MasterSchedule.master_id == master_id)
        count_statement = count_statement.where(MasterSchedule.master_id == master_id)
    total = int(await session.scalar(count_statement) or 0)
    rows = list((await session.scalars(
        statement.order_by(MasterSchedule.master_id, MasterSchedule.weekday)
        .offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "master_id": row.master_id, "weekday": row.weekday,
         "start_time": row.start_time.isoformat(), "end_time": row.end_time.isoformat()}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)


@router.post("/schedules", status_code=status.HTTP_201_CREATED)
async def create_schedule(
    payload: ScheduleWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    if await session.get(Master, payload.master_id) is None:
        raise HTTPException(status_code=404, detail={"code": "master_not_found", "message": "Мастер не найден"})
    row = MasterSchedule(**payload.model_dump())
    session.add(row)
    await session.flush()
    _audit(session, admin, "create", "master_schedule", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.patch("/schedules/{schedule_id}")
async def update_schedule(
    schedule_id: int,
    payload: ScheduleWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(MasterSchedule, schedule_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "График не найден"})
    if await session.get(Master, payload.master_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "master_not_found", "message": "Мастер не найден"},
        )
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    _audit(session, admin, "update", "master_schedule", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(
    schedule_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(MasterSchedule, schedule_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "График не найден"})
    await session.delete(row)
    _audit(session, admin, "delete", "master_schedule", schedule_id)
    await session.commit()
    return {"status": "ok"}


@router.get("/time-blocks")
async def admin_time_blocks(
    session: Annotated[AsyncSession, Depends(get_session)],
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    statement = select(TimeBlock)
    count_statement = select(func.count(TimeBlock.id))
    salon = await session.get(SalonSettings, 1)
    zone = ZoneInfo(salon.salon_timezone if salon else settings.salon_timezone)
    start_utc = (
        datetime.combine(date_from, time.min, zone).astimezone(UTC)
        if date_from else None
    )
    end_utc = (
        datetime.combine(date_to + timedelta(days=1), time.min, zone).astimezone(UTC)
        if date_to else None
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_date_range", "message": "Начальная дата позже конечной"},
        )
    if start_utc is not None:
        statement = statement.where(TimeBlock.end_at > start_utc)
        count_statement = count_statement.where(TimeBlock.end_at > start_utc)
    if end_utc is not None:
        statement = statement.where(TimeBlock.start_at < end_utc)
        count_statement = count_statement.where(TimeBlock.start_at < end_utc)
    total = int(await session.scalar(count_statement) or 0)
    rows = list((await session.scalars(
        statement.order_by(TimeBlock.start_at)
        .offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "master_id": row.master_id, "room_id": row.room_id,
         "start_at": row.start_at, "end_at": row.end_at, "reason": row.reason}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)


@router.post("/time-blocks", status_code=status.HTTP_201_CREATED)
async def create_time_block(
    payload: TimeBlockWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    if payload.master_id is not None and await session.get(Master, payload.master_id) is None:
        raise HTTPException(status_code=404, detail={"code": "master_not_found", "message": "Мастер не найден"})
    if payload.room_id is not None and await session.get(Room, payload.room_id) is None:
        raise HTTPException(status_code=404, detail={"code": "room_not_found", "message": "Помещение не найдено"})
    row = TimeBlock(**payload.model_dump())
    session.add(row)
    await session.flush()
    _audit(session, admin, "create", "time_block", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.patch("/time-blocks/{block_id}")
async def update_time_block(
    block_id: int,
    payload: TimeBlockWrite,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(TimeBlock, block_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Блокировка не найдена"})
    if payload.master_id is not None and await session.get(Master, payload.master_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "master_not_found", "message": "Мастер не найден"},
        )
    if payload.room_id is not None and await session.get(Room, payload.room_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "room_not_found", "message": "Помещение не найдено"},
        )
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    _audit(session, admin, "update", "time_block", row.id)
    await session.commit()
    return {"id": row.id, **payload.model_dump()}


@router.delete("/time-blocks/{block_id}")
async def delete_time_block(
    block_id: int,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    row = await session.get(TimeBlock, block_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Блокировка не найдена"})
    await session.delete(row)
    _audit(session, admin, "delete", "time_block", block_id)
    await session.commit()
    return {"status": "ok"}


@router.get("/bookings")
async def admin_bookings(
    session: Annotated[AsyncSession, Depends(get_session)],
    date_from: date | None = None,
    date_to: date | None = None,
    booking_status: str | None = Query(default=None, alias="status"),
    master_id: int | None = Query(default=None, ge=1),
    room_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    statement = (
        select(Booking, Service.title, Room.name, Master.full_name)
        .join(Service, Service.id == Booking.service_id)
        .join(Room, Room.id == Booking.room_id)
        .outerjoin(Master, Master.id == Booking.master_id)
    )
    count_statement = select(func.count(Booking.id))
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_date_range", "message": "Начальная дата позже конечной"},
        )
    salon = await session.get(SalonSettings, 1)
    zone = ZoneInfo(salon.salon_timezone if salon else settings.salon_timezone)
    if date_from:
        start_utc = datetime.combine(date_from, time.min, zone).astimezone(UTC)
        statement = statement.where(Booking.start_at >= start_utc)
        count_statement = count_statement.where(Booking.start_at >= start_utc)
    if date_to:
        end_utc = datetime.combine(date_to + timedelta(days=1), time.min, zone).astimezone(UTC)
        statement = statement.where(Booking.start_at < end_utc)
        count_statement = count_statement.where(Booking.start_at < end_utc)
    if booking_status:
        statement = statement.where(Booking.status == booking_status)
        count_statement = count_statement.where(Booking.status == booking_status)
    if master_id is not None:
        statement = statement.where(Booking.master_id == master_id)
        count_statement = count_statement.where(Booking.master_id == master_id)
    if room_id is not None:
        statement = statement.where(Booking.room_id == room_id)
        count_statement = count_statement.where(Booking.room_id == room_id)
    total = int(await session.scalar(count_statement) or 0)
    result = await session.execute(
        statement.order_by(Booking.start_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    items = []
    for booking, service_title, room_name, master_name in result.all():
        items.append({
            "id": booking.id, "code": booking.code, "service_title": service_title,
            "master_name": master_name, "room_name": room_name,
            "guest_name": booking.guest_name, "guest_phone": mask_phone(booking.guest_phone),
            "start_at": booking.start_at, "end_at": booking.end_at,
            "duration_min": booking.duration_min, "price_minor": booking.price_minor,
            "status": booking.status, "hold_expires_at": booking.hold_expires_at,
        })
    return _pagination(page, page_size, total, items)


@router.get("/bookings/{booking_id}")
async def admin_booking_detail(
    booking_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    booking = await session.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Бронь не найдена"})
    service = await session.get(Service, booking.service_id)
    room = await session.get(Room, booking.room_id)
    master = await session.get(Master, booking.master_id) if booking.master_id else None
    addons = list((await session.scalars(
        select(BookingAddon).where(BookingAddon.booking_id == booking.id)
    )).all())
    return {
        "id": booking.id, "code": booking.code,
        "service_title": service.title if service else None,
        "master_name": master.full_name if master else None,
        "room_name": room.name if room else None,
        "guest_name": booking.guest_name, "guest_phone": booking.guest_phone,
        "guest_email": booking.guest_email, "start_at": booking.start_at,
        "end_at": booking.end_at, "end_with_buffer": booking.end_with_buffer,
        "duration_min": booking.duration_min, "price_minor": booking.price_minor,
        "status": booking.status, "hold_expires_at": booking.hold_expires_at,
        "health_notes": booking.health_notes,
        "contraindications_ack": booking.contraindications_ack,
        "personal_data_consent": booking.personal_data_consent,
        "consent_at": booking.consent_at, "policy_version": booking.policy_version,
        "addons": [
            {"title": row.title, "price_minor": row.price_minor,
             "extra_duration_min": row.extra_duration_min}
            for row in addons
        ],
    }


@router.patch("/bookings/{booking_id}/status")
async def patch_booking_status(
    booking_id: int,
    payload: BookingStatusPatch,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
) -> dict[str, str]:
    released: tuple[int, datetime, int | None] | None = None
    async with immediate_session() as session:
        booking = await session.get(Booking, booking_id)
        if booking is None:
            raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Бронь не найдена"})
        previous_status = booking.status
        try:
            await transition_booking_status(session, booking, payload.status)
        except BookingError as exc:
            raise HTTPException(status_code=409, detail={"code": "invalid_status_transition", "message": str(exc)}) from exc
        if payload.status in {"cancelled", "expired"}:
            released = (booking.service_id, booking.start_at, booking.master_id)
        _audit(session, admin, f"status:{previous_status}->{payload.status}", "booking", booking.id)
        result = {"code": booking.code, "status": booking.status}
    if released:
        try:
            await notify_waitlist_for_open_slot(*released)
        except Exception as exc:
            logger.error(
                "waitlist_notification_failed booking_id=%s error_type=%s",
                booking_id,
                type(exc).__name__,
            )
    return result


@router.get("/waitlist")
async def admin_waitlist(
    session: Annotated[AsyncSession, Depends(get_session)],
    waitlist_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    statement = select(Waitlist)
    count_statement = select(func.count(Waitlist.id))
    if waitlist_status:
        statement = statement.where(Waitlist.status == waitlist_status)
        count_statement = count_statement.where(Waitlist.status == waitlist_status)
    total = int(await session.scalar(count_statement) or 0)
    rows = list((await session.scalars(
        statement.order_by(Waitlist.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "service_id": row.service_id, "master_id": row.master_id,
         "desired_date": row.desired_date, "time_from": row.time_from,
         "time_to": row.time_to, "guest_name": row.guest_name,
         "guest_phone": mask_phone(row.guest_phone),
         "guest_email": mask_email(row.guest_email) if row.guest_email else None,
         "status": row.status, "personal_data_consent": row.personal_data_consent,
         "consent_at": row.consent_at, "policy_version": row.policy_version,
         "created_at": row.created_at}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)


@router.patch("/waitlist/{entry_id}")
async def patch_waitlist(
    entry_id: int,
    payload: WaitlistStatusPatch,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(Waitlist, entry_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Заявка не найдена"})
    allowed = {
        "waiting": {"notified", "booked", "expired"},
        "notified": {"waiting", "booked", "expired"},
        "booked": set(),
        "expired": {"waiting"},
    }
    if payload.status != row.status and payload.status not in allowed[row.status]:
        raise HTTPException(
            status_code=409,
            detail={"code": "invalid_status_transition", "message": "Недопустимый переход статуса заявки"},
        )
    row.status = payload.status
    _audit(session, admin, f"status:{payload.status}", "waitlist", row.id)
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.get("/promo-videos")
async def admin_promo_videos(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, object]]:
    rows = list((await session.scalars(
        select(PromoVideo).order_by(PromoVideo.sort_order, PromoVideo.id)
    )).all())
    return [
        {"slot_key": row.slot_key, "title": row.title, "subtitle": row.subtitle,
         "video_url": f"/media/{row.video_url}" if row.video_url else None,
         "webm_url": f"/media/{row.webm_url}" if row.webm_url else None,
         "poster_url": f"/media/{row.poster_url}" if row.poster_url else None,
         "duration_sec": row.duration_sec, "is_active": row.is_active,
         "sort_order": row.sort_order}
        for row in rows
    ]


@router.post("/promo-videos/{slot_key}/upload")
async def upload_promo_media(
    slot_key: str,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
    file: UploadFile = File(...),
    kind: Literal["video", "poster"] = Query(default="video"),
) -> dict[str, object]:
    if slot_key not in VIDEO_SLOTS:
        raise HTTPException(status_code=404, detail={"code": "slot_not_found", "message": "Видеослот не найден"})
    row = await session.scalar(select(PromoVideo).where(PromoVideo.slot_key == slot_key))
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "slot_not_found", "message": "Видеослот не найден"})
    try:
        relative_path = await save_upload(file, kind)
    except UploadError as exc:
        raise HTTPException(status_code=415, detail={"code": "upload_rejected", "message": str(exc)}) from exc
    old_paths: list[str | None] = []
    if kind == "poster":
        old_paths.append(row.poster_url)
        row.poster_url = relative_path
    elif Path(relative_path).suffix == ".webm":
        old_paths.append(row.webm_url)
        row.webm_url = relative_path
    else:
        old_paths.append(row.video_url)
        row.video_url = relative_path
    _audit(session, admin, f"upload:{kind}", "promo_video", slot_key)
    try:
        await session.commit()
    except Exception:
        await remove_media(relative_path)
        raise
    for old_path in old_paths:
        if old_path and old_path != relative_path:
            await remove_media(old_path)
    return {"slot_key": slot_key, "kind": kind, "path": relative_path}


@router.patch("/promo-videos/{slot_key}")
async def patch_promo_video(
    slot_key: str,
    payload: PromoVideoPatch,
    admin: Annotated[AdminUser, Depends(require_role("owner", "manager"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    if slot_key not in VIDEO_SLOTS:
        raise HTTPException(status_code=404, detail={"code": "slot_not_found", "message": "Видеослот не найден"})
    row = await session.scalar(select(PromoVideo).where(PromoVideo.slot_key == slot_key))
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "slot_not_found", "message": "Видеослот не найден"})
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(row, key, value)
    _audit(session, admin, "update", "promo_video", slot_key)
    await session.commit()
    return {"slot_key": row.slot_key, "title": row.title, "subtitle": row.subtitle,
            "is_active": row.is_active, "sort_order": row.sort_order}


@router.get("/settings")
async def get_salon_settings(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(SalonSettings, 1)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "settings_missing", "message": "Настройки салона не созданы"})
    return {
        "currency": row.currency, "salon_timezone": row.salon_timezone,
        "working_hours": row.working_hours, "slot_step_min": row.slot_step_min,
        "booking_horizon_days": row.booking_horizon_days,
        "pending_ttl_minutes": row.pending_ttl_minutes,
        "cancel_before_hours": row.cancel_before_hours, "auto_confirm": row.auto_confirm,
    }


@router.patch("/settings")
async def patch_salon_settings(
    payload: SalonSettingsPatch,
    admin: Annotated[AdminUser, Depends(require_role("owner"))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    row = await session.get(SalonSettings, 1)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "settings_missing", "message": "Настройки салона не созданы"})
    values = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "salon_timezone" in values:
        try:
            ZoneInfo(values["salon_timezone"])
        except ZoneInfoNotFoundError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_timezone", "message": "Неизвестная таймзона"}) from exc
    if "currency" in values:
        values["currency"] = values["currency"].upper()
    for key, value in values.items():
        setattr(row, key, value)
    _audit(session, admin, "update", "salon_settings", row.id)
    await session.commit()
    return await get_salon_settings(session)


@router.get("/audit-log")
async def admin_audit_log(
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    total = int(await session.scalar(select(func.count(AuditLog.id))) or 0)
    rows = list((await session.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )).all())
    items = [
        {"id": row.id, "admin_id": row.admin_id, "action": row.action,
         "entity": row.entity, "entity_id": row.entity_id, "created_at": row.created_at}
        for row in rows
    ]
    return _pagination(page, page_size, total, items)
