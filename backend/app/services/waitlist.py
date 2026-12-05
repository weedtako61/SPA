"""Waitlist registration and opt-in notifications when matching capacity is released."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.config import settings
from app.database import immediate_session
from app.models import Master, SalonSettings, Service, Waitlist, utc_now
from app.services.notifications import notification_service


class WaitlistError(ValueError):
    """Waitlist request is invalid."""


async def create_waitlist_entry(
    *,
    service_id: int,
    master_id: int | None,
    desired_date: date,
    time_from: time,
    time_to: time,
    guest_name: str,
    guest_phone: str,
    guest_email: str | None,
    personal_data_consent: bool,
    policy_version: str,
) -> Waitlist:
    if time_from >= time_to:
        raise WaitlistError("Время окончания должно быть позже начала")
    if not personal_data_consent:
        raise WaitlistError("Для листа ожидания требуется согласие на обработку персональных данных")

    async with immediate_session() as session:
        salon = await session.get(SalonSettings, 1)
        if salon is None:
            raise WaitlistError("Настройки салона не найдены")
        now_local = datetime.now(ZoneInfo(salon.salon_timezone)).date()
        if desired_date < now_local:
            raise WaitlistError("Нельзя добавить прошедшую дату в лист ожидания")
        if desired_date > now_local + timedelta(days=salon.booking_horizon_days):
            raise WaitlistError("Дата выходит за горизонт онлайн-записи")
        service = await session.get(Service, service_id)
        if service is None or not service.is_active:
            raise WaitlistError("Услуга не найдена или недоступна")
        if master_id is not None:
            from app.models import master_services

            compatible = await session.scalar(
                select(master_services.c.master_id).where(
                    master_services.c.master_id == master_id,
                    master_services.c.service_id == service_id,
                )
            )
            master = await session.get(Master, master_id)
            if compatible is None or master is None or not master.is_active:
                raise WaitlistError("Выбранный мастер не оказывает эту услугу")

        entry = Waitlist(
            service_id=service_id,
            master_id=master_id,
            desired_date=desired_date,
            time_from=time_from,
            time_to=time_to,
            guest_name=guest_name,
            guest_phone=guest_phone,
            guest_email=guest_email,
            personal_data_consent=True,
            consent_at=utc_now(),
            policy_version=policy_version,
            status="waiting",
        )
        session.add(entry)
        await session.flush()
        await session.refresh(entry)
        return entry


async def notify_waitlist_for_open_slot(
    service_id: int,
    start_at: datetime,
    master_id: int | None,
) -> int:
    """Claim matching waitlist entries, then send a link without reserving the slot."""

    claimed: list[Waitlist] = []

    async with immediate_session() as session:
        salon = await session.get(SalonSettings, 1)
        if salon is None:
            return 0
        service = await session.get(Service, service_id)
        if service is None:
            return 0
        service_slug = service.slug
        local_start = start_at.astimezone(ZoneInfo(salon.salon_timezone))
        local_date = local_start.date()
        local_time = local_start.time().replace(tzinfo=None)
        statement = select(Waitlist).where(
            Waitlist.service_id == service_id,
            Waitlist.desired_date == local_date,
            Waitlist.time_from <= local_time,
            Waitlist.time_to > local_time,
            Waitlist.status == "waiting",
        )
        rows = list((await session.scalars(statement.order_by(Waitlist.created_at))).all())
        for row in rows:
            if row.master_id is not None and row.master_id != master_id:
                continue
            row.status = "notified"
            claimed.append(row)
        await session.flush()

    sent = 0
    for row in claimed:
        query = (
            f"service={service_slug}&date={local_date.isoformat()}"
            f"&time={local_time.strftime('%H:%M')}"
        )
        if row.master_id is not None:
            query += f"&master_id={row.master_id}"
        link = f"{settings.public_web_url.rstrip('/')}/booking?{query}"
        message = (
            f"В AQUASPA появилось подходящее время {local_time.strftime('%H:%M')} "
            f"на {local_date.isoformat()}. Запись не зарезервирована. "
            f"Открыть доступные слоты: {link}"
        )
        try:
            await notification_service.notify_guest(
                phone=row.guest_phone,
                email=row.guest_email,
                subject="Освободилось время в AQUASPA",
                message=message,
            )
            sent += 1
        except Exception:
            async with immediate_session() as session:
                current = await session.get(Waitlist, row.id)
                if current is not None and current.status == "notified":
                    current.status = "waiting"
    return sent
