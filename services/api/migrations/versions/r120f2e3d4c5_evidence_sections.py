"""evidence v1.1 sections: metrics, schema fields, redacted samples

Slice 2 (PB-096). `stream_type` becomes nullable because a data dictionary and
a record sample describe the client's systems, not one value stream, and
`redaction` records a declaration made at upload.

Every cascade is declared here and in `db_models`, so `create_all` and a
migrated database agree.

Revision ID: r120f2e3d4c5
Revises: q110e1d2c3b4
Create Date: 2026-11-26 00:00:00.000000

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql


revision = "r120f2e3d4c5"
down_revision = "q110e1d2c3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "evidence_snapshots",
        "stream_type",
        existing_type=sqlmodel.sql.sqltypes.AutoString(),
        nullable=True,
    )
    op.add_column(
        "evidence_snapshots",
        sa.Column("redaction", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    )

    op.create_table(
        "evidence_metrics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("period_start", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("period_end", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["evidence_snapshots.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_metrics_snapshot_id"),
        "evidence_metrics",
        ["snapshot_id"],
        unique=False,
    )

    op.create_table(
        "evidence_schema_fields",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("object_name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("field_name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("data_type", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("nullable", sa.Boolean(), nullable=True),
        sa.Column("relates_to", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["evidence_snapshots.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_schema_fields_snapshot_id"),
        "evidence_schema_fields",
        ["snapshot_id"],
        unique=False,
    )

    op.create_table(
        "evidence_samples",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("object_name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["evidence_snapshots.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_samples_snapshot_id"),
        "evidence_samples",
        ["snapshot_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_evidence_samples_snapshot_id"), table_name="evidence_samples"
    )
    op.drop_table("evidence_samples")
    op.drop_index(
        op.f("ix_evidence_schema_fields_snapshot_id"),
        table_name="evidence_schema_fields",
    )
    op.drop_table("evidence_schema_fields")
    op.drop_index(
        op.f("ix_evidence_metrics_snapshot_id"), table_name="evidence_metrics"
    )
    op.drop_table("evidence_metrics")

    op.drop_column("evidence_snapshots", "redaction")

    # A snapshot with no stream cannot go back into a NOT NULL column. Deleting
    # it to make the downgrade succeed would destroy evidence to tidy a schema,
    # so this refuses and says what to do instead.
    stranded = (
        op.get_bind()
        .execute(
            sa.text("SELECT count(*) FROM evidence_snapshots WHERE stream_type IS NULL")
        )
        .scalar()
    )
    if stranded:
        raise RuntimeError(
            f"{stranded} evidence snapshot(s) have no stream_type, which this "
            "downgrade cannot represent. Assign a stream or delete those "
            "snapshots deliberately, then downgrade again."
        )
    op.alter_column(
        "evidence_snapshots",
        "stream_type",
        existing_type=sqlmodel.sql.sqltypes.AutoString(),
        nullable=False,
    )
