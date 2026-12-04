"""Add media library and service media attachments.

Revision ID: 0003_media_library
Revises: 0002_admin_security
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_media_library"
down_revision: Union[str, None] = "0002_admin_security"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "media_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("alt_text", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("uploaded_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["uploaded_by"], ["admin_users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("storage_key", name="uq_media_assets_storage_key"),
        sa.CheckConstraint("media_type IN ('image', 'video')", name="ck_media_assets_type"),
        sa.CheckConstraint("size_bytes > 0", name="ck_media_assets_size"),
    )
    op.create_index("ix_media_assets_storage_key", "media_assets", ["storage_key"], unique=True)
    op.create_index("ix_media_assets_created_at", "media_assets", ["created_at"])

    op.create_table(
        "service_media",
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("media_id", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_id"], ["media_assets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("service_id", "media_id"),
    )
    op.create_index("ix_service_media_media_id", "service_media", ["media_id"])


def downgrade() -> None:
    op.drop_index("ix_service_media_media_id", table_name="service_media")
    op.drop_table("service_media")
    op.drop_index("ix_media_assets_created_at", table_name="media_assets")
    op.drop_index("ix_media_assets_storage_key", table_name="media_assets")
    op.drop_table("media_assets")
