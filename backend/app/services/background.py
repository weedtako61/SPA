"""Periodic cleanup for expired booking holds and retained health notes."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import settings
from app.database import immediate_session
from app.models import Booking
from app.services.waitlist import notify_waitlist_for_open_slot

logger = logging.getLogger("aquaspa.background")


async def maintenance_once() -> tuple[int, int]:
    """Expire pending holds and erase health notes after configured retention."""

    now = datetime.now(UTC)
    expired_slots: list[tuple[int, datetime, int | None]] = []
    purged_count = 0

    async with immediate_session() as session:
        expired = list(
            (
                await session.scalars(
                    select(Booking).where(
                        Booking.status == "pending",
                        Booking.hold_expires_at.is_not(None),
                        Booking.hold_expires_at <= now,
                    )
                )
            ).all()
        )
        for booking in expired:
            booking.status = "expired"
            booking.hold_expires_at = None
            expired_slots.append(
                (booking.service_id, booking.start_at, booking.master_id)
            )

        retention_cutoff = now - timedelta(days=settings.health_notes_retention_days)
        old_notes = list(
            (
                await session.scalars(
                    select(Booking).where(
                        Booking.health_notes.is_not(None),
                        Booking.end_at < retention_cutoff,
                    )
                )
            ).all()
        )
        for booking in old_notes:
            booking.health_notes = None
            purged_count += 1

    for service_id, start_at, master_id in expired_slots:
        try:
            await notify_waitlist_for_open_slot(service_id, start_at, master_id)
        except Exception as exc:
            logger.error(
                "waitlist_notification_failed service_id=%s error_type=%s",
                service_id,
                type(exc).__name__,
            )

    if expired_slots or purged_count:
        logger.info(
            "maintenance_complete expired_bookings=%d purged_health_notes=%d",
            len(expired_slots),
            purged_count,
        )
    return len(expired_slots), purged_count


async def maintenance_loop(interval_seconds: int = 30) -> None:
    """Run cleanup repeatedly until application shutdown cancels the task."""

    while True:
        try:
            await maintenance_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error(
                "maintenance_iteration_failed error_type=%s", type(exc).__name__
            )
        await asyncio.sleep(interval_seconds)
