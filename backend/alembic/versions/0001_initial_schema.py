"""Create the initial AQUASPA relational schema.

Revision ID: 0001_initial_schema
Revises:
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="manager"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('owner', 'manager')", name="ck_admin_users_role"),
        sa.UniqueConstraint("email", name="uq_admin_users_email"),
    )
    op.create_index("ix_admin_users_email", "admin_users", ["email"], unique=True)

    op.create_table(
        "service_categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("slug", name="uq_service_categories_slug"),
    )

    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("zone_type", sa.String(20), nullable=False),
        sa.Column("temp_c", sa.Integer(), nullable=True),
        sa.Column("humidity_pct", sa.Integer(), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint(
            "zone_type IN ('banya', 'hammam', 'sauna', 'spa_room')",
            name="ck_rooms_zone_type",
        ),
        sa.CheckConstraint("capacity >= 1", name="ck_rooms_capacity_positive"),
        sa.CheckConstraint(
            "humidity_pct IS NULL OR (humidity_pct >= 0 AND humidity_pct <= 100)",
            name="ck_rooms_humidity_range",
        ),
        sa.UniqueConstraint("name", name="uq_rooms_name"),
    )

    op.create_table(
        "addons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("extra_duration_min", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("price_minor >= 0", name="ck_addons_price_nonnegative"),
        sa.CheckConstraint(
            "extra_duration_min >= 0", name="ck_addons_duration_nonnegative"
        ),
        sa.UniqueConstraint("title", name="uq_addons_title"),
    )

    op.create_table(
        "masters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("specialty", sa.String(160), nullable=False, server_default=""),
        sa.Column("experience_years", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bio", sa.Text(), nullable=False, server_default=""),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("full_name", name="uq_masters_full_name"),
    )

    op.create_table(
        "salon_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="RUB"),
        sa.Column(
            "salon_timezone", sa.String(80), nullable=False, server_default="Europe/Moscow"
        ),
        sa.Column("working_hours", sa.JSON(), nullable=False),
        sa.Column("slot_step_min", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("booking_horizon_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("pending_ttl_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("cancel_before_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("auto_confirm", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "promo_videos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slot_key", sa.String(32), nullable=False),
        sa.Column("title", sa.String(160), nullable=False, server_default=""),
        sa.Column("subtitle", sa.String(300), nullable=False, server_default=""),
        sa.Column("video_url", sa.String(500), nullable=True),
        sa.Column("webm_url", sa.String(500), nullable=True),
        sa.Column("poster_url", sa.String(500), nullable=True),
        sa.Column("duration_sec", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "slot_key IN ('hero_ambient', 'reel_banya', 'reel_hammam', 'reel_thermal')",
            name="ck_promo_videos_slot_key",
        ),
        sa.CheckConstraint(
            "duration_sec IS NULL OR duration_sec >= 0",
            name="ck_promo_videos_duration",
        ),
        sa.UniqueConstraint("slot_key", name="uq_promo_videos_slot_key"),
    )

    op.create_table(
        "services",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "category_id",
            sa.Integer(),
            sa.ForeignKey("service_categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("short_desc", sa.String(300), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("buffer_min", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("requires_master", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("min_lead_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("duration_min > 0", name="ck_services_duration_positive"),
        sa.CheckConstraint("buffer_min >= 0", name="ck_services_buffer_nonnegative"),
        sa.CheckConstraint("price_minor >= 0", name="ck_services_price_nonnegative"),
        sa.CheckConstraint(
            "min_lead_minutes >= 0", name="ck_services_min_lead_nonnegative"
        ),
        sa.UniqueConstraint("slug", name="uq_services_slug"),
    )
    op.create_index(
        "ix_services_category_active_sort",
        "services",
        ["category_id", "is_active", "sort_order"],
    )

    op.create_table(
        "service_rooms",
        sa.Column(
            "service_id",
            sa.Integer(),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "room_id",
            sa.Integer(),
            sa.ForeignKey("rooms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("service_id", "room_id"),
    )

    op.create_table(
        "service_addons",
        sa.Column(
            "service_id",
            sa.Integer(),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "addon_id",
            sa.Integer(),
            sa.ForeignKey("addons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("service_id", "addon_id"),
    )

    op.create_table(
        "master_services",
        sa.Column(
            "master_id",
            sa.Integer(),
            sa.ForeignKey("masters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "service_id",
            sa.Integer(),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("master_id", "service_id"),
    )

    op.create_table(
        "master_schedules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "master_id",
            sa.Integer(),
            sa.ForeignKey("masters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint(
            "weekday >= 0 AND weekday <= 6", name="ck_master_schedules_weekday"
        ),
        sa.CheckConstraint("start_time < end_time", name="ck_master_schedules_time_order"),
    )
    op.create_index(
        "ix_master_schedules_master_weekday",
        "master_schedules",
        ["master_id", "weekday"],
    )

    op.create_table(
        "time_blocks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "master_id",
            sa.Integer(),
            sa.ForeignKey("masters.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "room_id",
            sa.Integer(),
            sa.ForeignKey("rooms.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(300), nullable=False, server_default=""),
        sa.CheckConstraint(
            "(master_id IS NOT NULL) OR (room_id IS NOT NULL)",
            name="ck_time_blocks_target_required",
        ),
        sa.CheckConstraint("start_at < end_at", name="ck_time_blocks_time_order"),
    )
    op.create_index(
        "ix_time_blocks_master_period", "time_blocks", ["master_id", "start_at", "end_at"]
    )
    op.create_index(
        "ix_time_blocks_room_period", "time_blocks", ["room_id", "start_at", "end_at"]
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "admin_id",
            sa.Integer(),
            sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("entity", sa.String(100), nullable=False),
        sa.Column("entity_id", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_log_created_at", "audit_log", ["created_at"])

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column(
            "service_id",
            sa.Integer(),
            sa.ForeignKey("services.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "master_id",
            sa.Integer(),
            sa.ForeignKey("masters.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "room_id",
            sa.Integer(),
            sa.ForeignKey("rooms.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("guest_name", sa.String(80), nullable=False),
        sa.Column("guest_phone", sa.String(20), nullable=False),
        sa.Column("guest_email", sa.String(320), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_with_buffer", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("hold_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("health_notes", sa.String(1000), nullable=True),
        sa.Column(
            "contraindications_ack", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "personal_data_consent", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("policy_version", sa.String(40), nullable=False, server_default=""),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'completed', 'cancelled', 'no_show', 'expired')",
            name="ck_bookings_status",
        ),
        sa.CheckConstraint("duration_min > 0", name="ck_bookings_duration_positive"),
        sa.CheckConstraint("price_minor >= 0", name="ck_bookings_price_nonnegative"),
        sa.UniqueConstraint("code", name="uq_bookings_code"),
        sa.UniqueConstraint("idempotency_key", name="uq_bookings_idempotency_key"),
    )
    op.create_index(
        "ix_bookings_room_start_buffer", "bookings", ["room_id", "start_at", "end_with_buffer"]
    )
    op.create_index(
        "ix_bookings_master_start_buffer",
        "bookings",
        ["master_id", "start_at", "end_with_buffer"],
    )
    op.create_index("ix_bookings_status", "bookings", ["status"])
    op.create_index("ix_bookings_phone_status", "bookings", ["guest_phone", "status"])
    op.create_index("ix_bookings_guest_phone", "bookings", ["guest_phone"])

    op.create_table(
        "booking_addons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Integer(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "addon_id",
            sa.Integer(),
            sa.ForeignKey("addons.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("extra_duration_min", sa.Integer(), nullable=False),
    )
    op.create_index("ix_booking_addons_booking_id", "booking_addons", ["booking_id"])

    op.create_table(
        "waitlist",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "service_id",
            sa.Integer(),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "master_id",
            sa.Integer(),
            sa.ForeignKey("masters.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("desired_date", sa.Date(), nullable=False),
        sa.Column("time_from", sa.Time(), nullable=False),
        sa.Column("time_to", sa.Time(), nullable=False),
        sa.Column("guest_name", sa.String(80), nullable=False),
        sa.Column("guest_phone", sa.String(20), nullable=False),
        sa.Column("guest_email", sa.String(320), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="waiting"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('waiting', 'notified', 'booked', 'expired')",
            name="ck_waitlist_status",
        ),
        sa.CheckConstraint("time_from < time_to", name="ck_waitlist_time_order"),
    )
    op.create_index(
        "ix_waitlist_service_date_status",
        "waitlist",
        ["service_id", "desired_date", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_waitlist_service_date_status", table_name="waitlist")
    op.drop_table("waitlist")
    op.drop_index("ix_booking_addons_booking_id", table_name="booking_addons")
    op.drop_table("booking_addons")
    op.drop_index("ix_bookings_guest_phone", table_name="bookings")
    op.drop_index("ix_bookings_phone_status", table_name="bookings")
    op.drop_index("ix_bookings_status", table_name="bookings")
    op.drop_index("ix_bookings_master_start_buffer", table_name="bookings")
    op.drop_index("ix_bookings_room_start_buffer", table_name="bookings")
    op.drop_table("bookings")
    op.drop_index("ix_audit_log_created_at", table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_index("ix_time_blocks_room_period", table_name="time_blocks")
    op.drop_index("ix_time_blocks_master_period", table_name="time_blocks")
    op.drop_table("time_blocks")
    op.drop_index("ix_master_schedules_master_weekday", table_name="master_schedules")
    op.drop_table("master_schedules")
    op.drop_table("master_services")
    op.drop_table("service_addons")
    op.drop_table("service_rooms")
    op.drop_index("ix_services_category_active_sort", table_name="services")
    op.drop_table("services")
    op.drop_table("promo_videos")
    op.drop_table("salon_settings")
    op.drop_table("masters")
    op.drop_table("addons")
    op.drop_table("rooms")
    op.drop_table("service_categories")
    op.drop_index("ix_admin_users_email", table_name="admin_users")
    op.drop_table("admin_users")
