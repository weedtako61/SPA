"""Salon-timezone slot calculation and symmetric resource conflict checks."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from collections.abc import Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import (
    Addon,
    Booking,
    Master,
    MasterSchedule,
    Room,
    SalonSettings,
    Service,
    TimeBlock,
    master_services,
    service_addons,
    service_rooms,
)


class AvailabilityError(ValueError):
    """A requested date, service, or addon set is outside the bookable catalog."""


async def resolve_service_and_addons(
    session: AsyncSession,
    service_id: int,
    addon_ids: Sequence[int],
) -> tuple[Service, list[Addon], int, int]:
    service = await session.get(Service, service_id)
    if service is None or not service.is_active:
        raise AvailabilityError("Услуга не найдена или временно недоступна")

    if len(set(addon_ids)) != len(addon_ids):
        raise AvailabilityError("Повторяющиеся дополнения недопустимы")

    compatible_rows: list[Addon] = []
    if addon_ids:
        compatible_rows = list(
            (
                await session.scalars(
                    select(Addon)
                    .join(service_addons, service_addons.c.addon_id == Addon.id)
                    .where(
                        service_addons.c.service_id == service_id,
                        Addon.is_active.is_(True),
                        Addon.id.in_(addon_ids),
                    )
                    .order_by(Addon.id)
                )
            ).all()
        )
        if len(compatible_rows) != len(addon_ids):
            raise AvailabilityError("Одно или несколько дополнений не подходят к услуге")

    duration = service.duration_min + sum(row.extra_duration_min for row in compatible_rows)
    price = service.price_minor + sum(row.price_minor for row in compatible_rows)
    return service, compatible_rows, duration, price


async def _salon_settings(session: AsyncSession) -> SalonSettings:
    salon = await session.get(SalonSettings, 1)
    if salon is None:
        raise AvailabilityError("Настройки салона ещё не созданы")
    return salon


def _active_booking_predicate(now_utc: datetime) -> ColumnElement[bool]:
    return or_(
        Booking.status == "confirmed",
        and_(Booking.status == "pending", Booking.hold_expires_at > now_utc),
    )


async def _has_resource_conflict(
    session: AsyncSession,
    *,
    start_utc: datetime,
    end_with_buffer_utc: datetime,
    room_id: int,
    master_id: int | None,
    now_utc: datetime,
) -> bool:
    overlap = and_(
        Booking.start_at < end_with_buffer_utc,
        Booking.end_with_buffer > start_utc,
        _active_booking_predicate(now_utc),
    )
    room_busy = await session.scalar(
        select(Booking.id).where(Booking.room_id == room_id, overlap).limit(1)
    )
    if room_busy is not None:
        return True
    if master_id is not None:
        master_busy = await session.scalar(
            select(Booking.id).where(Booking.master_id == master_id, overlap).limit(1)
        )
        if master_busy is not None:
            return True

    block_overlap = and_(
        TimeBlock.start_at < end_with_buffer_utc,
        TimeBlock.end_at > start_utc,
    )
    room_block = await session.scalar(
        select(TimeBlock.id)
        .where(TimeBlock.room_id == room_id, block_overlap)
        .limit(1)
    )
    if room_block is not None:
        return True
    if master_id is not None:
        master_block = await session.scalar(
            select(TimeBlock.id)
            .where(TimeBlock.master_id == master_id, block_overlap)
            .limit(1)
        )
        if master_block is not None:
            return True
    return False


async def _candidate_masters(
    session: AsyncSession,
    service: Service,
    master_id: int | None,
) -> list[Master | None]:
    if not service.requires_master and master_id is None:
        return [None]

    statement = (
        select(Master)
        .join(master_services, master_services.c.master_id == Master.id)
        .where(
            master_services.c.service_id == service.id,
            Master.is_active.is_(True),
        )
    )
    if master_id is not None:
        statement = statement.where(Master.id == master_id)
    return list((await session.scalars(statement.order_by(Master.id))).all())


async def _master_has_schedule(
    session: AsyncSession,
    master_id: int,
    weekday: int,
    start_time: time,
    end_time: time,
) -> bool:
    schedule_id = await session.scalar(
        select(MasterSchedule.id).where(
            MasterSchedule.master_id == master_id,
            MasterSchedule.weekday == weekday,
            MasterSchedule.start_time <= start_time,
            MasterSchedule.end_time >= end_time,
        ).limit(1)
    )
    return schedule_id is not None


async def _daily_master_loads(
    session: AsyncSession,
    master_ids: list[int],
    day_start_utc: datetime,
    day_end_utc: datetime,
    now_utc: datetime,
) -> dict[int, int]:
    if not master_ids:
        return {}
    rows = await session.execute(
        select(Booking.master_id, func.count(Booking.id))
        .where(
            Booking.master_id.in_(master_ids),
            Booking.start_at < day_end_utc,
            Booking.end_with_buffer > day_start_utc,
            _active_booking_predicate(now_utc),
        )
        .group_by(Booking.master_id)
    )
    return {master_id: count for master_id, count in rows.all() if master_id is not None}


async def calculate_availability(
    session: AsyncSession,
    service_id: int,
    target_date: date,
    master_id: int | None = None,
    addon_ids: Sequence[int] = (),
    now: datetime | None = None,
) -> list[dict[str, object]]:
    """Return all available starts; each slot reserves one room and optional master."""

    service, _, duration, _ = await resolve_service_and_addons(
        session, service_id, addon_ids
    )
    salon = await _salon_settings(session)
    zone = ZoneInfo(salon.salon_timezone)
    now_utc = (now or datetime.now(UTC)).astimezone(UTC)
    local_now = now_utc.astimezone(zone)
    if target_date < local_now.date():
        raise AvailabilityError("Нельзя записаться на прошедшую дату")
    if target_date > local_now.date() + timedelta(days=salon.booking_horizon_days):
        raise AvailabilityError("Дата выходит за горизонт онлайн-записи")

    hours = salon.working_hours.get(str(target_date.weekday()))
    if not isinstance(hours, dict) or hours.get("closed") is True:
        return []
    open_value = hours.get("start")
    close_value = hours.get("end")
    if not isinstance(open_value, str) or not isinstance(close_value, str):
        raise AvailabilityError("Некорректно настроены рабочие часы салона")
    try:
        opening = time.fromisoformat(open_value)
        closing = time.fromisoformat(close_value)
    except ValueError as exc:
        raise AvailabilityError("Некорректно настроены рабочие часы салона") from exc
    if opening >= closing:
        return []

    local_day_start = datetime.combine(target_date, time.min, tzinfo=zone)
    local_day_end = local_day_start + timedelta(days=1)
    day_start_utc = local_day_start.astimezone(UTC)
    day_end_utc = local_day_end.astimezone(UTC)

    room_ids = list(
        (
            await session.scalars(
                select(Room.id)
                .join(service_rooms, service_rooms.c.room_id == Room.id)
                .where(
                    service_rooms.c.service_id == service.id,
                    Room.is_active.is_(True),
                )
                .order_by(Room.id)
            )
        ).all()
    )
    if not room_ids:
        raise AvailabilityError(
            "Для этой услуги не назначено активное помещение. Обратитесь к администратору салона."
        )

    masters = await _candidate_masters(session, service, master_id)
    if service.requires_master and not masters:
        raise AvailabilityError(
            "Для этой услуги ещё не назначен доступный мастер. Обратитесь к администратору салона."
        )
    actual_master_ids = [master.id for master in masters if master is not None]
    loads = await _daily_master_loads(
        session, actual_master_ids, day_start_utc, day_end_utc, now_utc
    )
    masters = sorted(
        masters,
        key=lambda item: (loads.get(item.id, 0), item.id) if item is not None else (-1, 0),
    )

    start_local = datetime.combine(target_date, opening, tzinfo=zone)
    close_local = datetime.combine(target_date, closing, tzinfo=zone)
    step = timedelta(minutes=salon.slot_step_min)
    service_duration = timedelta(minutes=duration)
    buffer_duration = timedelta(minutes=service.buffer_min)
    earliest = local_now + timedelta(minutes=service.min_lead_minutes)
    slots: list[dict[str, object]] = []

    candidate = start_local
    while candidate + service_duration + buffer_duration <= close_local:
        candidate_end = candidate + service_duration
        candidate_end_with_buffer = candidate_end + buffer_duration
        start_utc = candidate.astimezone(UTC)
        end_utc = candidate_end.astimezone(UTC)
        end_buffer_utc = candidate_end_with_buffer.astimezone(UTC)

        if candidate >= earliest:
            assigned: tuple[int | None, int] | None = None
            for candidate_master in masters:
                if candidate_master is not None:
                    in_shift = await _master_has_schedule(
                        session,
                        candidate_master.id,
                        target_date.weekday(),
                        candidate.timetz().replace(tzinfo=None),
                        candidate_end_with_buffer.timetz().replace(tzinfo=None),
                    )
                    if not in_shift:
                        continue

                for candidate_room_id in room_ids:
                    conflict = await _has_resource_conflict(
                        session,
                        start_utc=start_utc,
                        end_with_buffer_utc=end_buffer_utc,
                        room_id=candidate_room_id,
                        master_id=candidate_master.id if candidate_master else None,
                        now_utc=now_utc,
                    )
                    if not conflict:
                        assigned = (
                            candidate_master.id if candidate_master else None,
                            candidate_room_id,
                        )
                        break
                if assigned is not None:
                    break

            if assigned is not None:
                slots.append(
                    {
                        "start_at": start_utc,
                        "end_at": end_utc,
                        "master_id": assigned[0],
                        "room_id": assigned[1],
                    }
                )
        candidate += step

    return slots
