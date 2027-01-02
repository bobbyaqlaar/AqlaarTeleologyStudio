"""a client's platforms, and what an application runs on (PB-108)

An application that is there already runs on no platform that is known.

Going back drops the table and the column, and with them what people entered.

Revision ID: y190a9b0c1d2
Revises: x180f8a9b0c1
Create Date: 2027-01-02 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "y190a9b0c1d2"
down_revision = "x180f8a9b0c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platforms",
        sa.Column(
            "engagement_id",
            sa.String(),
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("owner_function", sa.String(), nullable=True),
        sa.Column("owner_contact", sa.String(), nullable=True),
        sa.Column("origin", sa.String(), nullable=True),
        sa.Column("in_use_since", sa.Date(), nullable=True),
        sa.Column("in_use_since_approximate", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_index(
        "uq_platforms_name",
        "platforms",
        ["engagement_id", sa.text("lower(name)")],
        unique=True,
    )
    op.add_column(
        "applications",
        sa.Column(
            "platform_ids",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("applications", "platform_ids")
    op.drop_table("platforms")
