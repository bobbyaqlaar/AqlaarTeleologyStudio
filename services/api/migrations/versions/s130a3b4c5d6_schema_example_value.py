"""evidence 1.2: an observed example value on a schema field

Slice 3 (PB-083). Schema discovery by an API adapter records one observed
value per field; a data-dictionary export leaves it null.

Revision ID: s130a3b4c5d6
Revises: r120f2e3d4c5
Create Date: 2026-12-01 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = "s130a3b4c5d6"
down_revision = "r120f2e3d4c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "evidence_schema_fields",
        sa.Column("example_value", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("evidence_schema_fields", "example_value")
