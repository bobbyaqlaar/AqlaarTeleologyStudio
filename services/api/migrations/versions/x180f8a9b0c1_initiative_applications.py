"""what an initiative replaces or changes (PB-108)

An initiative that is there already names no application.

Going back drops the column, and with it what people entered here.

Revision ID: x180f8a9b0c1
Revises: w170e7f8a9b0
Create Date: 2027-01-02 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "x180f8a9b0c1"
down_revision = "w170e7f8a9b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "initiatives",
        sa.Column(
            "applications",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("initiatives", "applications")
