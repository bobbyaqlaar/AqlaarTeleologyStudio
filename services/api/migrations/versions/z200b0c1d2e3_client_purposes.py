"""the client's own purpose, and what it wants for each business value (PB-109)

No engagement has one until a consultant writes it. No goal and no initiative
changes: a business value that a row does not hold reads as nothing stated.

Going back drops the table, and with it what people entered.

Revision ID: z200b0c1d2e3
Revises: y190a9b0c1d2
Create Date: 2027-01-02 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "z200b0c1d2e3"
down_revision = "y190a9b0c1d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "client_purposes",
        sa.Column(
            "engagement_id",
            sa.String(),
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("statement", sa.String(), nullable=False),
        sa.Column("ambitions", postgresql.JSONB(), nullable=False),
        sa.Column("updated_by_id", sa.String(), nullable=False),
        sa.Column("updated_by_name", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("client_purposes")
