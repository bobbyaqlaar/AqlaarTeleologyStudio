"""template packs cloned into engagements (PB-140)

Every cascade is declared here and in `db_models`, so `create_all` and a
migrated database agree. No foreign key to `template_*`: a clone outlives the
template rows it was copied from.

Revision ID: v160d6e7f8a9
Revises: u150c5d6e7f8
Create Date: 2026-12-30 00:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "v160d6e7f8a9"
down_revision = "u150c5d6e7f8"
branch_labels = None
depends_on = None


def _text(name: str, *, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.String(), nullable=nullable)


def _json(name: str) -> sa.Column:
    return sa.Column(name, postgresql.JSONB(astext_type=sa.Text()), nullable=False)


def _create_owned(name: str, owner: str, owner_table: str, *columns: sa.Column) -> None:
    """A table whose rows go with the row `owner` names."""
    op.create_table(
        name,
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            owner,
            sa.String(),
            sa.ForeignKey(f"{owner_table}.id", ondelete="CASCADE"),
            nullable=False,
        ),
        *columns,
    )
    op.create_index(f"ix_{name}_{owner}", name, [owner])


def _create_part(name: str, *columns: sa.Column) -> None:
    _create_owned(
        name, "engagement_pack_id", "engagement_packs", _text("derived_from"), *columns
    )


def upgrade() -> None:
    _create_owned(
        "engagement_packs",
        "engagement_id",
        "engagements",
        _text("pack_id"),
        sa.Column("pack_version", sa.Integer(), nullable=False),
        _text("name"),
        _text("layer"),
        _text("source", nullable=True),
        _text("source_version", nullable=True),
        _text("licence", nullable=True),
        _text("licence_verified_at", nullable=True),
        sa.Column("attribution", sa.Text(), nullable=True),
        _json("dependencies"),
        _text("cloned_by"),
        _text("cloned_by_name"),
        _text("cloned_at"),
    )
    _create_part(
        "engagement_components",
        _text("pattern"),
        _text("key"),
        _text("label"),
        sa.Column("definition", sa.Text(), nullable=True),
        _json("args"),
        _text("source_ref", nullable=True),
    )
    _create_part(
        "engagement_attributes",
        _text("component_id"),
        _text("key"),
        _text("label"),
        _text("datatype"),
        sa.Column("definition", sa.Text(), nullable=True),
        _text("unit", nullable=True),
        sa.Column("is_key", sa.Boolean(), nullable=False),
        sa.Column("min_cardinality", sa.Integer(), nullable=True),
        sa.Column("max_cardinality", sa.Integer(), nullable=True),
    )
    _create_part(
        "engagement_edges",
        _text("pattern"),
        _text("from_id"),
        _text("to_id"),
        _text("label", nullable=True),
        _json("args"),
        _text("source_ref", nullable=True),
    )
    _create_part(
        "engagement_axioms",
        _text("anchor_id", nullable=True),
        _text("form"),
        _text("pattern", nullable=True),
        _json("args"),
        sa.Column("turtle", sa.Text(), nullable=True),
        sa.Column("plain_language", sa.Text(), nullable=True),
        _text("status"),
        _text("source_ref", nullable=True),
    )


def downgrade() -> None:
    for name in (
        "engagement_axioms",
        "engagement_edges",
        "engagement_attributes",
        "engagement_components",
        "engagement_packs",
    ):
        op.drop_table(name)
