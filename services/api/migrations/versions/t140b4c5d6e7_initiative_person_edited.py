"""initiatives: whether a person wrote or edited the content (PB-110)

Existing rows get false: until this revision no screen could edit one.

Revision ID: t140b4c5d6e7
Revises: s130a3b4c5d6
Create Date: 2026-12-28 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "t140b4c5d6e7"
down_revision = "s130a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "initiatives",
        sa.Column(
            "edited_by_person",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("initiatives", "edited_by_person")
