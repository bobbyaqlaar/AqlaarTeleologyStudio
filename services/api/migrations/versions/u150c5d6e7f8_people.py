"""people: who has signed in (PB-139)

Starts empty. A person appears the next time they open the engagement list.

Revision ID: u150c5d6e7f8
Revises: t140b4c5d6e7
Create Date: 2026-12-28 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "u150c5d6e7f8"
down_revision = "t140b4c5d6e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "people",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=True),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("people")
