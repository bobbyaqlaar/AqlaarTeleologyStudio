"""add objectives jsonb to teleology_rows for Step 4 Target State (PB-090)

Revision ID: c8e4f1a2b3d0
Revises: a7c9e2f4b1d8
Create Date: 2026-11-22 04:10:00.000000

Design: .agent-rfc/designs/wizard-step4-target-state.md
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "c8e4f1a2b3d0"
down_revision = "a7c9e2f4b1d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "teleology_rows",
        sa.Column(
            "objectives",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("teleology_rows", "objectives")
