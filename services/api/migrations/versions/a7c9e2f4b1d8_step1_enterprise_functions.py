"""add enterprise_functions jsonb column to engagements for step 1 directory

Revision ID: a7c9e2f4b1d8
Revises: f2b7c9d1e3a4
Create Date: 2026-11-22 03:20:00.000000

Design: .agent-rfc/designs/wizard-step1-scope-directory.md
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "a7c9e2f4b1d8"
down_revision = "f2b7c9d1e3a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "engagements",
        sa.Column(
            "enterprise_functions",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("engagements", "enterprise_functions")
