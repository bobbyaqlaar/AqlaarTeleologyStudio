"""record licence verification and draft-mapping on template packs

Revision ID: p100a1b2c3d4
Revises: c8e4f1a2b3d0
Create Date: 2026-11-24 12:00:00.000000

Design: .agent-rfc/designs/pb-100-pack-publish-gate.md
"""

from __future__ import annotations

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = "p100a1b2c3d4"
down_revision = "c8e4f1a2b3d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "template_packs",
        sa.Column(
            "licence_verified_at", sqlmodel.sql.sqltypes.AutoString(), nullable=True
        ),
    )
    op.add_column(
        "template_packs",
        sa.Column(
            "mapping_draft",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("template_packs", "mapping_draft")
    op.drop_column("template_packs", "licence_verified_at")
