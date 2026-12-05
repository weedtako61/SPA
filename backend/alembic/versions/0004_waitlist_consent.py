"""Record consent metadata for waitlist requests.

Revision ID: 0004_waitlist_consent
Revises: 0003_media_library
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_waitlist_consent"
down_revision: Union[str, None] = "0003_media_library"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "waitlist",
        sa.Column(
            "personal_data_consent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "waitlist",
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "waitlist",
        sa.Column("policy_version", sa.String(length=40), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("waitlist", "policy_version")
    op.drop_column("waitlist", "consent_at")
    op.drop_column("waitlist", "personal_data_consent")
