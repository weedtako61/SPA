"""Transactional booking creation, public token access, cancellation, and calendar export."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.config import settings
from app.database import immediate_session
from app.models import Booking, BookingAddon, Master, Room, SalonSettings, Service
from app.models.base import utc_now
from app.services.slots import AvailabilityError, calculate_availability, resolve_service_and_addons

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

class BookingError(ValueError):
    """A booking could not be created, viewed, or changed."""


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _cancel_token(idempotency_key: str | None, code: str) -> str:
    if idempotency_key:
        payload = f"aquaspa-cancel:{idempotency_key}:{code}".encode("utf-8")
        return hmac.new(settings.secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return secrets.token_urlsafe(32)


def _new_booking_code() -> str:
    return "AQ-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def _booking_created_payload(
    booking: Booking,
    service_title: str,
    cancel_token: str,
    currency: str,
) -> dict[str, Any]:
    return {
        "code": booking.code,
        "status": booking.status,
        "service_title": service_title,
        "start_at": booking.start_at,
        "end_at": booking.end_at,
        "duration_min": booking.duration_min,
        "price_minor": booking.price_minor,
        "currency": currency,
        "hold_expires_at": booking.hold_expires_at,
        "cancel_token": cancel_token,
        "cancel_url": (
            f"{settings.public_web_url.rstrip('/')}/booking/cancel"
            f"?code={booking.code}&token={cancel_token}"
        ),
    }


async def create_booking(
    *,
    service_id: int,
    start_at: datetime,
    master_id: int | None,
    addon_ids: list[int],
    guest_name: str,
    guest_phone: str,
    guest_email: str | None,
    health_notes: str | None,
    contraindications_ack: bool,
    personal_data_consent: bool,
    idempotency_key: str,
) -> dict[str, Any]:
    """Check availability and reserve the selected resource in one IMMEDIATE transaction."""

    if not personal_data_consent:
        raise BookingError("Необходимо согласие на обработку персональных данных")
    if not contraindications_ack:
        raise BookingError("Подтвердите ознакомление с противопоказаниями")
    if not idempotency_key or not 8 <= len(idempotency_key) <= 128:
        raise BookingError("Заголовок Idempotency-Key обязателен (8–128 символов)")
    if start_at.tzinfo is None or start_at.utcoffset() is None:
        raise BookingError("Дата начала должна содержать часовой пояс")

    requested_start = start_at.astimezone(UTC)
    now = utc_now()
    async with immediate_session() as session:
        existing = await session.scalar(
            select(Booking).where(Booking.idempotency_key == idempotency_key)
        )
        if existing is not None:
            existing_service = await session.get(Service, existing.service_id)
            salon = await session.get(SalonSettings, 1)
            token = _cancel_token(idempotency_key, existing.code)
            if not hmac.compare_digest(existing.token_hash, _token_digest(token)):
                raise BookingError("Ключ идемпотентности конфликтует с существующей записью")
            return _booking_created_payload(
                existing,
                existing_service.title if existing_service else "Услуга",
                token,
                salon.currency if salon else settings.currency,
            )

        phone_active_count = await session.scalar(
            select(func.count(Booking.id)).where(
                Booking.guest_phone == guest_phone,
                Booking.start_at >= now,
                or_active_booking(now),
            )
        )
        if int(phone_active_count or 0) >= 3:
            raise BookingError("Для одного номера телефона допускается не более трёх активных броней")

        salon = await session.get(SalonSettings, 1)
        if salon is None:
            raise BookingError("Настройки салона не найдены")
        service, addons, duration_min, price_minor = await resolve_service_and_addons(
            session, service_id, addon_ids
        )
        try:
            slots = await calculate_availability(
                session,
                service_id,
                requested_start.astimezone(ZoneInfo(salon.salon_timezone)).date(),
                master_id,
                addon_ids,
                now=now,
            )
        except AvailabilityError as exc:
            raise BookingError(str(exc)) from exc

        chosen = next(
            (
                slot for slot in slots
                if slot["start_at"] == requested_start
            ),
            None,
        )
        if chosen is None:
            raise BookingError("Выбранное время уже недоступно. Обновите список слотов")

        auto_confirm = salon.auto_confirm
        hold_expires_at = None if auto_confirm else now + timedelta(
            minutes=salon.pending_ttl_minutes
        )
        code = _new_booking_code()
        while await session.scalar(select(Booking.id).where(Booking.code == code)) is not None:
            code = _new_booking_code()

        end_at = requested_start + timedelta(minutes=duration_min)
        end_with_buffer = end_at + timedelta(minutes=service.buffer_min)
        cancel_token = _cancel_token(idempotency_key, code)
        booking = Booking(
            code=code,
            service_id=service.id,
            master_id=chosen["master_id"],
            room_id=chosen["room_id"],
            guest_name=guest_name,
            guest_phone=guest_phone,
            guest_email=str(guest_email) if guest_email else None,
            start_at=requested_start,
            end_at=end_at,
            end_with_buffer=end_with_buffer,
            duration_min=duration_min,
            price_minor=price_minor,
            status="confirmed" if auto_confirm else "pending",
            hold_expires_at=hold_expires_at,
            health_notes=health_notes,
            contraindications_ack=True,
            personal_data_consent=True,
            consent_at=now,
            policy_version=settings.policy_version,
            token_hash=_token_digest(cancel_token),
            idempotency_key=idempotency_key,
        )
        session.add(booking)
        await session.flush()
        for addon in addons:
            session.add(
                BookingAddon(
                    booking_id=booking.id,
                    addon_id=addon.id,
                    title=addon.title,
                    price_minor=addon.price_minor,
                    extra_duration_min=addon.extra_duration_min,
                )
            )
        await session.flush()
        return _booking_created_payload(booking, service.title, cancel_token, salon.currency)


def or_active_booking(now: datetime) -> ColumnElement[bool]:
    return or_(
        Booking.status == "confirmed",
        and_(Booking.status == "pending", Booking.hold_expires_at > now),
    )


async def get_public_booking(
    session: AsyncSession,
    code: str,
    token: str,
) -> dict[str, Any]:
    booking = await session.scalar(select(Booking).where(Booking.code == code))
    if booking is None or not hmac.compare_digest(
        booking.token_hash, _token_digest(token)
    ):
        raise BookingError("Бронь не найдена")
    service = await session.get(Service, booking.service_id)
    room = await session.get(Room, booking.room_id)
    master = None
    if booking.master_id is not None:
        master = await session.get(Master, booking.master_id)
    salon = await session.get(SalonSettings, 1)
    return {
        "code": booking.code,
        "status": booking.status,
        "service_title": service.title if service else "Услуга",
        "start_at": booking.start_at,
        "end_at": booking.end_at,
        "duration_min": booking.duration_min,
        "price_minor": booking.price_minor,
        "currency": salon.currency if salon else settings.currency,
        "room_name": room.name if room else "Помещение",
        "master_name": master.full_name if master else None,
    }


async def cancel_booking(code: str, token: str) -> dict[str, str]:
    async with immediate_session() as session:
        booking = await session.scalar(select(Booking).where(Booking.code == code))
        if booking is None or not hmac.compare_digest(
            booking.token_hash, _token_digest(token)
        ):
            raise BookingError("Бронь не найдена")
        if booking.status not in {"pending", "confirmed"}:
            raise BookingError("Эту бронь нельзя отменить")
        salon = await session.get(SalonSettings, 1)
        cancel_before_hours = salon.cancel_before_hours if salon else 24
        if booking.start_at - utc_now() < timedelta(hours=cancel_before_hours):
            raise BookingError(
                f"Отмена возможна не позднее чем за {cancel_before_hours} часов до визита"
            )
        booking.status = "cancelled"
        booking.hold_expires_at = None
        await session.flush()
        return {
            "code": booking.code,
            "status": booking.status,
            "message": "Запись отменена",
        }


async def get_booking_for_ics(
    session: AsyncSession,
    code: str,
    token: str,
) -> tuple[Booking, str]:
    booking = await session.scalar(select(Booking).where(Booking.code == code))
    if booking is None or not hmac.compare_digest(
        booking.token_hash, _token_digest(token)
    ):
        raise BookingError("Бронь не найдена")
    service = await session.get(Service, booking.service_id)
    return booking, service.title if service else "AQUASPA"


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r", "\\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def build_ics(booking: Booking, service_title: str) -> str:
    """Render a minimal RFC 5545 calendar event with UTC timestamps."""

    def stamp(value: datetime) -> str:
        return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")

    summary = _ics_escape(f"AQUASPA — {service_title}")
    description = _ics_escape(f"Код записи: {booking.code}")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//AQUASPA//Booking Calendar//RU",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{booking.code}@aquaspa",
        f"DTSTAMP:{stamp(utc_now())}",
        f"DTSTART:{stamp(booking.start_at)}",
        f"DTEND:{stamp(booking.end_at)}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines)


async def transition_booking_status(
    session: AsyncSession,
    booking: Booking,
    new_status: str,
) -> None:
    """Apply only the documented state machine transitions."""

    allowed = {
        "pending": {"confirmed", "cancelled", "expired"},
        "confirmed": {"completed", "cancelled", "no_show"},
        "completed": set(),
        "cancelled": set(),
        "no_show": set(),
        "expired": set(),
    }
    if new_status not in allowed.get(booking.status, set()):
        raise BookingError(f"Недопустимый переход статуса: {booking.status} → {new_status}")
    booking.status = new_status
    if new_status != "pending":
        booking.hold_expires_at = None
    await session.flush()
