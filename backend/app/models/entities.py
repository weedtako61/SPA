"""Database entities and association tables for the AQUASPA domain."""

from __future__ import annotations

from datetime import date, time
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Table,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UTCDateTime, utc_now


service_rooms = Table(
    "service_rooms",
    Base.metadata,
    Column("service_id", ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
    Column("room_id", ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False),
    PrimaryKeyConstraint("service_id", "room_id"),
)

service_addons = Table(
    "service_addons",
    Base.metadata,
    Column("service_id", ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
    Column("addon_id", ForeignKey("addons.id", ondelete="CASCADE"), nullable=False),
    PrimaryKeyConstraint("service_id", "addon_id"),
)

master_services = Table(
    "master_services",
    Base.metadata,
    Column("master_id", ForeignKey("masters.id", ondelete="CASCADE"), nullable=False),
    Column("service_id", ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
    PrimaryKeyConstraint("master_id", "service_id"),
)

service_media = Table(
    "service_media",
    Base.metadata,
    Column("service_id", ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
    Column("media_id", ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False),
    Column("sort_order", Integer, nullable=False, default=0),
    PrimaryKeyConstraint("service_id", "media_id"),
)


class AdminUser(Base):
    __tablename__ = "admin_users"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'manager')", name="ck_admin_users_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="manager")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100))
    entity: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MediaAsset(Base):
    """An uploaded file stored on the application filesystem, with safe public metadata."""

    __tablename__ = "media_assets"
    __table_args__ = (
        CheckConstraint("media_type IN ('image', 'video')", name="ck_media_assets_type"),
        CheckConstraint("size_bytes > 0", name="ck_media_assets_size"),
        Index("ix_media_assets_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    storage_key: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    original_name: Mapped[str] = mapped_column(String(255), default="")
    media_type: Mapped[str] = mapped_column(String(16))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    alt_text: Mapped[str] = mapped_column(String(255), default="")
    uploaded_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint(
            "zone_type IN ('banya', 'hammam', 'sauna', 'spa_room')",
            name="ck_rooms_zone_type",
        ),
        CheckConstraint("capacity >= 1", name="ck_rooms_capacity_positive"),
        CheckConstraint(
            "humidity_pct IS NULL OR (humidity_pct >= 0 AND humidity_pct <= 100)",
            name="ck_rooms_humidity_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    zone_type: Mapped[str] = mapped_column(String(20))
    temp_c: Mapped[int | None] = mapped_column(Integer, nullable=True)
    humidity_pct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, default=2)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_min > 0", name="ck_services_duration_positive"),
        CheckConstraint("buffer_min >= 0", name="ck_services_buffer_nonnegative"),
        CheckConstraint("price_minor >= 0", name="ck_services_price_nonnegative"),
        CheckConstraint("min_lead_minutes >= 0", name="ck_services_min_lead_nonnegative"),
        Index("ix_services_category_active_sort", "category_id", "is_active", "sort_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT")
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    short_desc: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    duration_min: Mapped[int] = mapped_column(Integer)
    buffer_min: Mapped[int] = mapped_column(Integer, default=15)
    price_minor: Mapped[int] = mapped_column(Integer)
    requires_master: Mapped[bool] = mapped_column(Boolean, default=False)
    min_lead_minutes: Mapped[int] = mapped_column(Integer, default=60)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Addon(Base):
    __tablename__ = "addons"
    __table_args__ = (
        CheckConstraint("price_minor >= 0", name="ck_addons_price_nonnegative"),
        CheckConstraint("extra_duration_min >= 0", name="ck_addons_duration_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), unique=True)
    price_minor: Mapped[int] = mapped_column(Integer)
    extra_duration_min: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Master(Base):
    __tablename__ = "masters"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(160), unique=True)
    specialty: Mapped[str] = mapped_column(String(160), default="")
    experience_years: Mapped[int] = mapped_column(Integer, default=0)
    bio: Mapped[str] = mapped_column(Text, default="")
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MasterSchedule(Base):
    __tablename__ = "master_schedules"
    __table_args__ = (
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_master_schedules_weekday"),
        CheckConstraint("start_time < end_time", name="ck_master_schedules_time_order"),
        Index("ix_master_schedules_master_weekday", "master_id", "weekday"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    master_id: Mapped[int] = mapped_column(
        ForeignKey("masters.id", ondelete="CASCADE")
    )
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class TimeBlock(Base):
    __tablename__ = "time_blocks"
    __table_args__ = (
        CheckConstraint(
            "(master_id IS NOT NULL) OR (room_id IS NOT NULL)",
            name="ck_time_blocks_target_required",
        ),
        CheckConstraint("start_at < end_at", name="ck_time_blocks_time_order"),
        Index("ix_time_blocks_master_period", "master_id", "start_at", "end_at"),
        Index("ix_time_blocks_room_period", "room_id", "start_at", "end_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    master_id: Mapped[int | None] = mapped_column(
        ForeignKey("masters.id", ondelete="CASCADE"), nullable=True
    )
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True
    )
    start_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    end_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), default="")


class SalonSettings(Base):
    __tablename__ = "salon_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    salon_timezone: Mapped[str] = mapped_column(String(80), default="Europe/Moscow")
    working_hours: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    slot_step_min: Mapped[int] = mapped_column(Integer, default=30)
    booking_horizon_days: Mapped[int] = mapped_column(Integer, default=90)
    pending_ttl_minutes: Mapped[int] = mapped_column(Integer, default=15)
    cancel_before_hours: Mapped[int] = mapped_column(Integer, default=24)
    auto_confirm: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[Any] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'completed', 'cancelled', 'no_show', 'expired')",
            name="ck_bookings_status",
        ),
        CheckConstraint("duration_min > 0", name="ck_bookings_duration_positive"),
        CheckConstraint("price_minor >= 0", name="ck_bookings_price_nonnegative"),
        Index("ix_bookings_room_start_buffer", "room_id", "start_at", "end_with_buffer"),
        Index("ix_bookings_master_start_buffer", "master_id", "start_at", "end_with_buffer"),
        Index("ix_bookings_status", "status"),
        Index("ix_bookings_phone_status", "guest_phone", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))
    master_id: Mapped[int | None] = mapped_column(
        ForeignKey("masters.id", ondelete="SET NULL"), nullable=True
    )
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    guest_name: Mapped[str] = mapped_column(String(80))
    guest_phone: Mapped[str] = mapped_column(String(20), index=True)
    guest_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    start_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    end_at: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    end_with_buffer: Mapped[Any] = mapped_column(UTCDateTime(), nullable=False)
    duration_min: Mapped[int] = mapped_column(Integer)
    price_minor: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    hold_expires_at: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
    health_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    contraindications_ack: Mapped[bool] = mapped_column(Boolean, default=False)
    personal_data_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(40), default="")
    token_hash: Mapped[str] = mapped_column(String(128))
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    updated_at: Mapped[Any] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )


class BookingAddon(Base):
    __tablename__ = "booking_addons"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    addon_id: Mapped[int | None] = mapped_column(
        ForeignKey("addons.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(160))
    price_minor: Mapped[int] = mapped_column(Integer)
    extra_duration_min: Mapped[int] = mapped_column(Integer)


class PromoVideo(Base):
    __tablename__ = "promo_videos"
    __table_args__ = (
        CheckConstraint(
            "slot_key IN ('hero_ambient', 'reel_banya', 'reel_hammam', 'reel_thermal')",
            name="ck_promo_videos_slot_key",
        ),
        CheckConstraint(
            "duration_sec IS NULL OR duration_sec >= 0",
            name="ck_promo_videos_duration",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slot_key: Mapped[str] = mapped_column(String(32), unique=True)
    title: Mapped[str] = mapped_column(String(160), default="")
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    webm_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    poster_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[Any] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now, nullable=False
    )


class Waitlist(Base):
    __tablename__ = "waitlist"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'notified', 'booked', 'expired')",
            name="ck_waitlist_status",
        ),
        CheckConstraint("time_from < time_to", name="ck_waitlist_time_order"),
        Index("ix_waitlist_service_date_status", "service_id", "desired_date", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    master_id: Mapped[int | None] = mapped_column(
        ForeignKey("masters.id", ondelete="SET NULL"), nullable=True
    )
    desired_date: Mapped[date] = mapped_column(Date)
    time_from: Mapped[time] = mapped_column(Time)
    time_to: Mapped[time] = mapped_column(Time)
    guest_name: Mapped[str] = mapped_column(String(80))
    guest_phone: Mapped[str] = mapped_column(String(20))
    guest_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    personal_data_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_at: Mapped[Any | None] = mapped_column(UTCDateTime(), nullable=True)
    policy_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="waiting")
    created_at: Mapped[Any] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
