"""Integration tests for the critical booking calculation and state machine."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SessionFactory
from app.models import Addon, Booking, Master, MasterSchedule, Room, Service, TimeBlock
from app.models.base import utc_now
from app.services.background import maintenance_once
from app.services.bookings import (
    BookingError,
    create_booking,
    get_public_booking,
    transition_booking_status,
)
from app.services.slots import calculate_availability


def future_salon_date(days: int = 3) -> date:
    return datetime.now(ZoneInfo(settings.salon_timezone)).date() + timedelta(days=days)


async def find_service(session: AsyncSession, slug: str) -> Service | None:
    return await session.scalar(select(Service).where(Service.slug == slug))


@pytest.mark.asyncio
async def test_booking_price_and_duration_are_recalculated_from_database(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "kedrovaya-sauna")
    addon = await db_session.scalar(
        select(Addon).where(Addon.title == "Арома-масло")
    )
    assert service is not None and addon is not None

    target_date = future_salon_date()
    slots = await calculate_availability(db_session, service.id, target_date)
    assert slots
    selected_start = slots[0]["start_at"]

    result = await create_booking(
        service_id=service.id,
        start_at=selected_start,
        master_id=None,
        addon_ids=[addon.id],
        guest_name="Ирина Тест",
        guest_phone="+79991234567",
        guest_email=None,
        health_notes="Пожелание не использовать сильные ароматы",
        contraindications_ack=True,
        personal_data_consent=True,
        idempotency_key="price-check-key-001",
    )

    assert result["price_minor"] == service.price_minor + addon.price_minor
    assert result["duration_min"] == service.duration_min + addon.extra_duration_min
    assert result["status"] == "pending"

    # create_booking commits through its own BEGIN IMMEDIATE session. Verify through
    # a fresh session so this test's earlier SQLite read snapshot cannot hide the commit.
    async with SessionFactory() as verify_session:
        saved = await verify_session.scalar(
            select(Booking).where(Booking.code == result["code"])
        )
        assert saved is not None
        assert saved.price_minor == service.price_minor + addon.price_minor
        assert saved.duration_min == service.duration_min + addon.extra_duration_min

    replay = await create_booking(
        service_id=service.id,
        start_at=selected_start,
        master_id=None,
        addon_ids=[addon.id],
        guest_name="Ирина Тест",
        guest_phone="+79991234567",
        guest_email=None,
        health_notes=None,
        contraindications_ack=True,
        personal_data_consent=True,
        idempotency_key="price-check-key-001",
    )
    assert replay["code"] == result["code"]
    assert replay["cancel_token"] == result["cancel_token"]

    async with SessionFactory() as verify_session:
        public_details = await get_public_booking(
            verify_session, result["code"], result["cancel_token"]
        )
    assert public_details["code"] == result["code"]
    assert "guest_name" not in public_details
    assert "guest_phone" not in public_details
    assert "guest_email" not in public_details
    assert "health_notes" not in public_details


@pytest.mark.asyncio
async def test_parallel_requests_for_same_slot_create_exactly_one_booking() -> None:
    async with SessionFactory() as session:
        service = await find_service(session, "kedrovaya-sauna")
        assert service is not None
        slots = await calculate_availability(session, service.id, future_salon_date())
        assert slots
        slot = slots[0]["start_at"]
        service_id = service.id

    async def attempt(number: int) -> str:
        try:
            result = await create_booking(
                service_id=service_id,
                start_at=slot,
                master_id=None,
                addon_ids=[],
                guest_name=f"Гость {number}",
                guest_phone="+79991234567",
                guest_email=None,
                health_notes=None,
                contraindications_ack=True,
                personal_data_consent=True,
                idempotency_key=f"concurrent-key-{number:04d}",
            )
            return str(result["code"])
        except BookingError:
            return "rejected"

    results = await asyncio.gather(*(attempt(number) for number in range(12)))
    successful = [value for value in results if value != "rejected"]
    assert len(successful) == 1

    async with SessionFactory() as session:
        count = await session.scalar(
            select(func.count(Booking.id)).where(
                Booking.service_id == service_id,
                Booking.start_at == slot,
                Booking.status.in_(["pending", "confirmed"]),
            )
        )
        assert count == 1


@pytest.mark.asyncio
async def test_booking_conflict_predicate_is_symmetric(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "kedrovaya-sauna")
    room = await db_session.scalar(
        select(Room).where(Room.name == "Кедровая сауна")
    )
    assert service is not None and room is not None
    day = future_salon_date()
    zone = ZoneInfo(settings.salon_timezone)
    existing_start = datetime.combine(day, time(10, 30), zone).astimezone(UTC)
    existing_end = existing_start + timedelta(minutes=60)
    existing = Booking(
        code="AQ-CONF01",
        service_id=service.id,
        room_id=room.id,
        master_id=None,
        guest_name="Занятый слот",
        guest_phone="+79991230001",
        guest_email=None,
        start_at=existing_start,
        end_at=existing_end,
        end_with_buffer=existing_end + timedelta(minutes=15),
        duration_min=60,
        price_minor=service.price_minor,
        status="confirmed",
        hold_expires_at=None,
        health_notes=None,
        contraindications_ack=True,
        personal_data_consent=True,
        consent_at=utc_now(),
        policy_version=settings.policy_version,
        token_hash="0" * 64,
    )
    db_session.add(existing)
    await db_session.commit()

    slots = await calculate_availability(db_session, service.id, day)
    start_times = {slot["start_at"].astimezone(zone).strftime("%H:%M") for slot in slots}
    # A slot starting before the existing booking still conflicts because its buffer overlaps it.
    assert "10:00" not in start_times
    # Slots starting during the existing activity or its buffer remain unavailable.
    assert "10:30" not in start_times
    assert "11:00" not in start_times
    assert "11:30" not in start_times
    assert "12:00" in start_times


@pytest.mark.asyncio
async def test_room_time_block_excludes_overlapping_slots_but_not_boundary(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "kedrovaya-sauna")
    room = await db_session.scalar(
        select(Room).where(Room.name == "Кедровая сауна")
    )
    assert service is not None and room is not None
    day = future_salon_date()
    zone = ZoneInfo(settings.salon_timezone)
    block_start = datetime.combine(day, time(10, 0), zone).astimezone(UTC)
    block_end = datetime.combine(day, time(11, 30), zone).astimezone(UTC)
    db_session.add(
        TimeBlock(
            room_id=room.id,
            master_id=None,
            start_at=block_start,
            end_at=block_end,
            reason="Техническое обслуживание",
        )
    )
    await db_session.commit()

    slots = await calculate_availability(db_session, service.id, day)
    start_times = {slot["start_at"].astimezone(zone).strftime("%H:%M") for slot in slots}
    assert "10:00" not in start_times
    assert "10:30" not in start_times
    assert "11:00" not in start_times
    assert "11:30" in start_times


@pytest.mark.asyncio
async def test_master_schedule_boundary_includes_buffer(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "korolevskiy-hammam")
    master = await db_session.scalar(
        select(Master).where(Master.full_name == "Мария Белова")
    )
    assert service is not None and master is not None
    day = future_salon_date()
    schedule = await db_session.scalar(
        select(MasterSchedule).where(
            MasterSchedule.master_id == master.id,
            MasterSchedule.weekday == day.weekday(),
        )
    )
    assert schedule is not None
    schedule.start_time = time(10, 0)
    schedule.end_time = time(11, 34)
    await db_session.commit()

    blocked = await calculate_availability(
        db_session, service.id, day, master_id=master.id
    )
    assert not blocked

    schedule.end_time = time(11, 35)
    await db_session.commit()
    available = await calculate_availability(
        db_session, service.id, day, master_id=master.id
    )
    assert available
    assert available[0]["start_at"].astimezone(
        ZoneInfo(settings.salon_timezone)
    ).strftime("%H:%M") == "10:00"


@pytest.mark.asyncio
async def test_pending_ttl_and_health_notes_retention(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "kedrovaya-sauna")
    room = await db_session.scalar(
        select(Room).where(Room.name == "Кедровая сауна")
    )
    assert service is not None and room is not None
    old_start = utc_now() - timedelta(days=settings.health_notes_retention_days + 2)
    booking = Booking(
        code="AQ-EXPIRE",
        service_id=service.id,
        room_id=room.id,
        master_id=None,
        guest_name="Старый гость",
        guest_phone="+79991230002",
        guest_email=None,
        start_at=old_start,
        end_at=old_start + timedelta(hours=1),
        end_with_buffer=old_start + timedelta(hours=1, minutes=15),
        duration_min=60,
        price_minor=service.price_minor,
        status="pending",
        hold_expires_at=utc_now() - timedelta(minutes=1),
        health_notes="Удалить по сроку хранения",
        contraindications_ack=True,
        personal_data_consent=True,
        consent_at=old_start,
        policy_version=settings.policy_version,
        token_hash="1" * 64,
    )
    db_session.add(booking)
    await db_session.commit()

    expired_count, purged_count = await maintenance_once()
    await db_session.refresh(booking)
    assert expired_count == 1
    assert purged_count == 1
    assert booking.status == "expired"
    assert booking.health_notes is None


@pytest.mark.asyncio
async def test_booking_state_machine_rejects_invalid_transitions(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "kedrovaya-sauna")
    room = await db_session.scalar(
        select(Room).where(Room.name == "Кедровая сауна")
    )
    assert service is not None and room is not None
    start = utc_now() + timedelta(days=2)
    booking = Booking(
        code="AQ-STATE1",
        service_id=service.id,
        room_id=room.id,
        guest_name="Тест статуса",
        guest_phone="+79991230003",
        start_at=start,
        end_at=start + timedelta(minutes=60),
        end_with_buffer=start + timedelta(minutes=75),
        duration_min=60,
        price_minor=service.price_minor,
        status="pending",
        token_hash="2" * 64,
        contraindications_ack=True,
        personal_data_consent=True,
        consent_at=utc_now(),
        policy_version=settings.policy_version,
    )
    db_session.add(booking)
    await db_session.flush()
    await transition_booking_status(db_session, booking, "confirmed")
    assert booking.status == "confirmed"
    with pytest.raises(BookingError):
        await transition_booking_status(db_session, booking, "expired")


@pytest.mark.asyncio
async def test_phone_cannot_hold_more_than_three_active_future_bookings() -> None:
    async with SessionFactory() as session:
        service = await find_service(session, "kedrovaya-sauna")
        assert service is not None
        slots = await calculate_availability(session, service.id, future_salon_date())
        assert len(slots) >= 10
        service_id = service.id
        starts = [slots[index]["start_at"] for index in (0, 3, 6, 9)]

    for index, start_at in enumerate(starts[:3]):
        await create_booking(
            service_id=service_id,
            start_at=start_at,
            master_id=None,
            addon_ids=[],
            guest_name=f"Один гость {index}",
            guest_phone="+79991234568",
            guest_email=None,
            health_notes=None,
            contraindications_ack=True,
            personal_data_consent=True,
            idempotency_key=f"phone-limit-key-{index:04d}",
        )

    with pytest.raises(BookingError, match="не более трёх"):
        await create_booking(
            service_id=service_id,
            start_at=starts[3],
            master_id=None,
            addon_ids=[],
            guest_name="Один гость",
            guest_phone="+79991234568",
            guest_email=None,
            health_notes=None,
            contraindications_ack=True,
            personal_data_consent=True,
            idempotency_key="phone-limit-key-0004",
        )


@pytest.mark.asyncio
async def test_master_conflict_blocks_second_available_room(db_session: AsyncSession) -> None:
    service = await find_service(db_session, "russkaya-banya-s-pareniem")
    master = await db_session.scalar(
        select(Master).where(Master.full_name == "Александр Волков")
    )
    room = await db_session.scalar(
        select(Room).where(Room.name == "Парная № 1")
    )
    assert service is not None and master is not None and room is not None

    day = future_salon_date()
    zone = ZoneInfo(settings.salon_timezone)
    start = datetime.combine(day, time(10, 0), zone).astimezone(UTC)
    end = start + timedelta(minutes=90)
    db_session.add(
        Booking(
            code="AQ-MASTER1",
            service_id=service.id,
            master_id=master.id,
            room_id=room.id,
            guest_name="Занятый мастер",
            guest_phone="+79991230004",
            start_at=start,
            end_at=end,
            end_with_buffer=end + timedelta(minutes=30),
            duration_min=90,
            price_minor=service.price_minor,
            status="confirmed",
            token_hash="3" * 64,
            contraindications_ack=True,
            personal_data_consent=True,
            consent_at=utc_now(),
            policy_version=settings.policy_version,
        )
    )
    await db_session.commit()

    slots = await calculate_availability(
        db_session, service.id, day, master_id=master.id
    )
    start_times = {slot["start_at"].astimezone(zone).strftime("%H:%M") for slot in slots}
    assert "10:00" not in start_times


@pytest.mark.asyncio
async def test_guest_can_cancel_only_with_secret_token() -> None:
    async with SessionFactory() as session:
        service = await find_service(session, "kedrovaya-sauna")
        assert service is not None
        slots = await calculate_availability(session, service.id, future_salon_date())
        assert slots
        service_id = service.id
        start_at = slots[0]["start_at"]

    result = await create_booking(
        service_id=service_id,
        start_at=start_at,
        master_id=None,
        addon_ids=[],
        guest_name="Гость для отмены",
        guest_phone="+79991234569",
        guest_email=None,
        health_notes=None,
        contraindications_ack=True,
        personal_data_consent=True,
        idempotency_key="guest-cancel-key-001",
    )

    from app.services.bookings import cancel_booking

    with pytest.raises(BookingError):
        await cancel_booking(result["code"], "wrong-secret-token")
    cancelled = await cancel_booking(result["code"], result["cancel_token"])
    assert cancelled["status"] == "cancelled"
