"""evidence store: snapshots and event-log rows

Evidence v1 slice 1 (PB-096). Both cascades are declared here and in
`db_models`, so `create_all` and a migrated database agree.

Revision ID: q110e1d2c3b4
Revises: p100a1b2c3d4
Create Date: 2026-11-25 00:00:00.000000

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql


revision = "q110e1d2c3b4"
down_revision = "p100a1b2c3d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evidence_snapshots",
        sa.Column("id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("engagement_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("stream_type", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "contract_version", sqlmodel.sql.sqltypes.AutoString(), nullable=False
        ),
        sa.Column("source_kind", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("source_system", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("source_name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("extract_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("extracted_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("extracted_by", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(
            ["engagement_id"],
            ["engagements.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_snapshots_engagement_id"),
        "evidence_snapshots",
        ["engagement_id"],
        unique=False,
    )

    op.create_table(
        "evidence_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("case_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("activity", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("occurred_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["evidence_snapshots.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_events_snapshot_id"),
        "evidence_events",
        ["snapshot_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_evidence_events_snapshot_id"), table_name="evidence_events")
    op.drop_table("evidence_events")
    op.drop_index(
        op.f("ix_evidence_snapshots_engagement_id"), table_name="evidence_snapshots"
    )
    op.drop_table("evidence_snapshots")
