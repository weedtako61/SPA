"""Public catalog, availability, booking, cancellation, calendar and waitlist routes."""

import logging
from datetime import date
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.models import (
    Addon,
    Booking,
    Master,
    MediaAsset,
    PromoVideo,
    Room,
    SalonSettings,
    Service,
    ServiceCategory,
    master_services,
    service_addons,
    service_media,
    service_rooms,
)
from app.schemas.api import (
    AvailabilityRead,
    BookingCreate,
    BookingCreated,
    BookingPublicRead,
    PromoVideoRead,
    WaitlistCreate,
)
from app.security.rate_limit import limiter
from app.services.bookings import (
    BookingError,
    build_ics,
    cancel_booking,
    create_booking,
    get_booking_for_ics,
    get_public_booking,
)
from app.services.notifications import notification_service
from app.services.slots import AvailabilityError, calculate_availability
from app.services.waitlist import (
    WaitlistError,
    create_waitlist_entry,
    notify_waitlist_for_open_slot,
)

logger = logging.getLogger("aquaspa.public")
router = APIRouter(tags=["public"])


def _media_url(value: str | None) -> str | None:
    return f"/media/{value}" if value else None


@router.get("/promo-videos", response_model=list[PromoVideoRead])
async def list_promo_videos(
    session: Annotated[AsyncSession, Depends(get_session)],
    preview: bool = Query(default=False),
) -> list[dict[str, object]]:
    statement = select(PromoVideo)
    if not preview:
        statement = statement.where(
            PromoVideo.is_active.is_(True),
            or_(
                PromoVideo.video_url.is_not(None),
                PromoVideo.webm_url.is_not(None),
                PromoVideo.poster_url.is_not(None),
            ),
        )
    rows = list(
        (
            await session.scalars(
                statement.order_by(PromoVideo.sort_order, PromoVideo.id)
            )
        ).all()
    )
    return [
        {
            "slot_key": row.slot_key,
            "title": row.title,
            "subtitle": row.subtitle,
            "video_url": _media_url(row.video_url),
            "webm_url": _media_url(row.webm_url),
            "poster_url": _media_url(row.poster_url),
            "duration_sec": row.duration_sec,
            "is_active": row.is_active,
            "sort_order": row.sort_order,
        }
        for row in rows
    ]


@router.get("/categories")
async def list_categories(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, object]]:
    """Return the active catalogue sections managed from the admin panel."""
    rows = list((await session.scalars(
        select(ServiceCategory)
        .where(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.sort_order, ServiceCategory.id)
    )).all())
    return [
        {
            "id": row.id,
            "slug": row.slug,
            "title": row.title,
            "description": row.description,
            "sort_order": row.sort_order,
        }
        for row in rows
    ]


@router.get("/services")
async def list_services(
    session: Annotated[AsyncSession, Depends(get_session)],
    category: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, object]:
    statement = (
        select(Service, ServiceCategory)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(Service.is_active.is_(True), ServiceCategory.is_active.is_(True))
    )
    count_statement = (
        select(func.count(Service.id))
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(Service.is_active.is_(True), ServiceCategory.is_active.is_(True))
    )
    if category:
        statement = statement.where(ServiceCategory.slug == category)
        count_statement = count_statement.where(ServiceCategory.slug == category)

    total = int(await session.scalar(count_statement) or 0)
    salon = await session.get(SalonSettings, 1)
    result = await session.execute(
        statement.order_by(Service.sort_order, Service.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items: list[dict[str, object]] = []
    for service, category_row in result.all():
        room = await session.scalar(
            select(Room)
            .join(service_rooms, service_rooms.c.room_id == Room.id)
            .where(service_rooms.c.service_id == service.id, Room.is_active.is_(True))
            .order_by(Room.id)
            .limit(1)
        )
        addons = list(
            (
                await session.scalars(
                    select(Addon)
                    .join(service_addons, service_addons.c.addon_id == Addon.id)
                    .where(
                        service_addons.c.service_id == service.id,
                        Addon.is_active.is_(True),
                    )
                    .order_by(Addon.id)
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
        items.append(
            {
                "id": service.id,
                "category": category_row.slug,
                "slug": service.slug,
                "title": service.title,
                "short_desc": service.short_desc,
                "description": service.description,
                "duration_min": service.duration_min,
                "buffer_min": service.buffer_min,
                "price_minor": service.price_minor,
                "requires_master": service.requires_master,
                "is_featured": service.is_featured,
                "temperature_c": room.temp_c if room else None,
                "humidity_pct": room.humidity_pct if room else None,
                "addons": [
                    {
                        "id": addon.id,
                        "title": addon.title,
                        "price_minor": addon.price_minor,
                        "extra_duration_min": addon.extra_duration_min,
                    }
                    for addon in addons
                ],
                "media": [
                    {
                        "id": asset.id,
                        "url": _media_url(asset.storage_key),
                        "media_type": asset.media_type,
                        "mime_type": asset.mime_type,
                        "size_bytes": asset.size_bytes,
                        "alt_text": asset.alt_text,
                        "sort_order": order,
                    }
                    for asset, order in media_rows
                ],
            }
        )
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "currency": salon.currency if salon else settings.currency,
    }


@router.get("/masters")
async def list_masters(
    session: Annotated[AsyncSession, Depends(get_session)],
    service_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    statement = select(Master).where(Master.is_active.is_(True))
    count_statement = select(func.count(Master.id)).where(Master.is_active.is_(True))
    if service_id is not None:
        statement = (
            statement.join(master_services, master_services.c.master_id == Master.id)
            .where(master_services.c.service_id == service_id)
        )
        count_statement = (
            count_statement.join(master_services, master_services.c.master_id == Master.id)
            .where(master_services.c.service_id == service_id)
        )
    total = int(await session.scalar(count_statement) or 0)
    masters = list(
        (
            await session.scalars(
                statement.order_by(Master.full_name)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    items = [
        {
            "id": master.id,
            "full_name": master.full_name,
            "specialty": master.specialty,
            "experience_years": master.experience_years,
            "bio": master.bio,
            "avatar_url": master.avatar_url,
        }
        for master in masters
    ]
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/availability", response_model=AvailabilityRead)
@limiter.limit("60/minute")
async def get_availability(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    service_id: int = Query(ge=1),
    date_value: date = Query(alias="date"),
    master_id: int | None = Query(default=None, ge=1),
    addon_ids: list[int] = Query(default=[]),
) -> dict[str, object]:
    try:
        slots = await calculate_availability(
            session, service_id, date_value, master_id, addon_ids
        )
    except AvailabilityError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "availability_invalid", "message": str(exc)},
        ) from exc
    return {
        "service_id": service_id,
        "date": date_value,
        "timezone": (await session.get(SalonSettings, 1)).salon_timezone,
        "slots": slots,
    }


async def _verify_turnstile(token: str | None, request: Request) -> None:
    if not settings.turnstile_secret_key:
        return
    if not token:
        raise HTTPException(
            status_code=400,
            detail={"code": "turnstile_required", "message": "Подтвердите проверку безопасности"},
        )
    remote_ip = request.client.host if request.client else ""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data={
                    "secret": settings.turnstile_secret_key,
                    "response": token,
                    "remoteip": remote_ip,
                },
            )
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=503,
            detail={"code": "turnstile_unavailable", "message": "Проверка безопасности временно недоступна"},
        ) from None
    if not result.get("success"):
        raise HTTPException(
            status_code=400,
            detail={"code": "turnstile_failed", "message": "Проверка безопасности не пройдена"},
        )


@router.post("/bookings", response_model=BookingCreated, status_code=201)
@limiter.limit("5/hour")
async def post_booking(
    request: Request,
    payload: BookingCreate,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> dict[str, object]:
    if payload.honeypot:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_submission", "message": "Не удалось обработать запрос"},
        )
    await _verify_turnstile(payload.turnstile_token, request)
    try:
        result = await create_booking(
            service_id=payload.service_id,
            start_at=payload.start_at,
            master_id=payload.master_id,
            addon_ids=payload.addon_ids,
            guest_name=payload.guest_name,
            guest_phone=payload.guest_phone,
            guest_email=str(payload.guest_email) if payload.guest_email else None,
            health_notes=payload.health_notes,
            contraindications_ack=payload.contraindications_ack,
            personal_data_consent=payload.personal_data_consent,
            idempotency_key=idempotency_key,
        )
    except (BookingError, AvailabilityError) as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "booking_rejected", "message": str(exc)},
        ) from exc

    try:
        await notification_service.notify_guest(
            phone=payload.guest_phone,
            email=str(payload.guest_email) if payload.guest_email else None,
            subject=f"Запись AQUASPA {result['code']}",
            message=(
                f"Запись: {result['service_title']}. "
                f"Код: {result['code']}. Статус: {result['status']}. "
                f"Отмена: {result['cancel_url']}"
            ),
        )
    except Exception as exc:
        logger.error(
            "booking_confirmation_notification_failed code=%s error_type=%s",
            result["code"],
            type(exc).__name__,
        )
    return result


@router.get("/bookings/{code}", response_model=BookingPublicRead)
async def get_booking(
    code: str,
    token: str = Query(min_length=16, max_length=256),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    try:
        return await get_public_booking(session, code, token)
    except BookingError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "booking_not_found", "message": str(exc)},
        ) from exc


@router.post("/bookings/{code}/cancel")
@limiter.limit("10/hour")
async def post_cancel_booking(
    request: Request,
    code: str,
    token: str = Query(min_length=16, max_length=256),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    try:
        await get_public_booking(session, code, token)
        booking = await session.scalar(select(Booking).where(Booking.code == code))
        if booking is None:
            raise BookingError("Бронь не найдена")
        service_id, start_at, master_id = (
            booking.service_id,
            booking.start_at,
            booking.master_id,
        )
        result = await cancel_booking(code, token)
        try:
            await notify_waitlist_for_open_slot(service_id, start_at, master_id)
        except Exception:
            logger.exception("waitlist_notification_failed code=%s", code)
        return result
    except BookingError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "booking_cancel_rejected", "message": str(exc)},
        ) from exc


@router.get("/bookings/{code}/ics")
async def booking_calendar(
    code: str,
    token: str = Query(min_length=16, max_length=256),
    session: AsyncSession = Depends(get_session),
) -> Response:
    try:
        booking, title = await get_booking_for_ics(session, code, token)
    except BookingError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "booking_not_found", "message": str(exc)},
        ) from exc
    return Response(
        content=build_ics(booking, title),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{code}.ics"'},
    )


@router.post("/waitlist", status_code=201)
@limiter.limit("5/hour")
async def post_waitlist(
    request: Request,
    payload: WaitlistCreate,
) -> dict[str, object]:
    if payload.honeypot:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_submission", "message": "Не удалось обработать запрос"},
        )
    await _verify_turnstile(payload.turnstile_token, request)
    try:
        entry = await create_waitlist_entry(
            service_id=payload.service_id,
            master_id=payload.master_id,
            desired_date=payload.desired_date,
            time_from=payload.time_from,
            time_to=payload.time_to,
            guest_name=payload.guest_name,
            guest_phone=payload.guest_phone,
            guest_email=str(payload.guest_email) if payload.guest_email else None,
            personal_data_consent=payload.personal_data_consent,
            policy_version=settings.policy_version,
        )
    except WaitlistError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "waitlist_invalid", "message": str(exc)},
        ) from exc
    return {"status": entry.status, "message": "Вы добавлены в лист ожидания"}
