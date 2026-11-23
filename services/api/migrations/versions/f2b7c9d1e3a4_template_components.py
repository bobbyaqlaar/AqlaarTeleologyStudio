"""template component model (packs, components, attributes, edges, axioms)

Revision ID: f2b7c9d1e3a4
Revises: e1a2b3c4d5f6
Create Date: 2026-09-15 12:00:00.000000

Design: .agent-rfc/designs/template-component-model-s1.md
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects.postgresql import JSONB


revision = "f2b7c9d1e3a4"
down_revision = "e1a2b3c4d5f6"
branch_labels = None
depends_on = None

_STR = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "template_packs",
        sa.Column("id", _STR(), nullable=False),
        sa.Column("name", _STR(), nullable=False),
        sa.Column("layer", _STR(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", _STR(), nullable=False),
        sa.Column("source", _STR(), nullable=True),
        sa.Column("source_version", _STR(), nullable=True),
        sa.Column("licence", _STR(), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=True),
        sa.Column("content_hash", _STR(), nullable=False),
        sa.Column("created_at", _STR(), nullable=False),
        sa.Column("updated_at", _STR(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "template_pack_dependencies",
        sa.Column("pack_id", sa.String(), nullable=False),
        sa.Column("depends_on", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["pack_id"], ["template_packs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["depends_on"], ["template_packs.id"]),
        sa.PrimaryKeyConstraint("pack_id", "depends_on"),
    )
    op.create_table(
        "template_components",
        sa.Column("id", _STR(), nullable=False),
        sa.Column("pack_id", sa.String(), nullable=False),
        sa.Column("pattern", _STR(), nullable=False),
        sa.Column("key", _STR(), nullable=False),
        sa.Column("label", _STR(), nullable=False),
        sa.Column("definition", sa.Text(), nullable=True),
        sa.Column("args", JSONB(), nullable=True),
        sa.Column("source_ref", _STR(), nullable=True),
        sa.ForeignKeyConstraint(["pack_id"], ["template_packs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pack_id", "key", name="uq_template_components_pack_key"),
    )
    op.create_index(
        "ix_template_components_pack_id", "template_components", ["pack_id"]
    )
    op.create_table(
        "template_attributes",
        sa.Column("id", _STR(), nullable=False),
        sa.Column("pack_id", sa.String(), nullable=False),
        sa.Column("component_id", sa.String(), nullable=False),
        sa.Column("key", _STR(), nullable=False),
        sa.Column("label", _STR(), nullable=False),
        sa.Column("datatype", _STR(), nullable=False),
        sa.Column("definition", sa.Text(), nullable=True),
        sa.Column("unit", _STR(), nullable=True),
        sa.Column("is_key", sa.Boolean(), nullable=False),
        sa.Column("min_cardinality", sa.Integer(), nullable=True),
        sa.Column("max_cardinality", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["pack_id"], ["template_packs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["component_id"], ["template_components.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "component_id", "key", name="uq_template_attributes_component_key"
        ),
    )
    op.create_index(
        "ix_template_attributes_pack_id", "template_attributes", ["pack_id"]
    )
    op.create_index(
        "ix_template_attributes_component_id", "template_attributes", ["component_id"]
    )
    op.create_table(
        "template_edges",
        sa.Column("id", _STR(), nullable=False),
        sa.Column("pack_id", sa.String(), nullable=False),
        sa.Column("pattern", _STR(), nullable=False),
        sa.Column("from_id", _STR(), nullable=False),
        sa.Column("to_id", _STR(), nullable=False),
        sa.Column("label", _STR(), nullable=True),
        sa.Column("args", JSONB(), nullable=True),
        sa.Column("source_ref", _STR(), nullable=True),
        sa.ForeignKeyConstraint(["pack_id"], ["template_packs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_template_edges_pack_id", "template_edges", ["pack_id"])
    op.create_index(op.f("ix_template_edges_from_id"), "template_edges", ["from_id"])
    op.create_index(op.f("ix_template_edges_to_id"), "template_edges", ["to_id"])
    op.create_table(
        "template_axioms",
        sa.Column("id", _STR(), nullable=False),
        sa.Column("pack_id", sa.String(), nullable=False),
        sa.Column("anchor_id", _STR(), nullable=True),
        sa.Column("form", _STR(), nullable=False),
        sa.Column("pattern", _STR(), nullable=True),
        sa.Column("args", JSONB(), nullable=True),
        sa.Column("turtle", sa.Text(), nullable=True),
        sa.Column("plain_language", sa.Text(), nullable=True),
        sa.Column("status", _STR(), nullable=False),
        sa.Column("source_ref", _STR(), nullable=True),
        sa.ForeignKeyConstraint(["pack_id"], ["template_packs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_template_axioms_pack_id", "template_axioms", ["pack_id"])
    op.create_index(
        op.f("ix_template_axioms_anchor_id"), "template_axioms", ["anchor_id"]
    )
    op.create_table(
        "template_axiom_refs",
        sa.Column("axiom_id", sa.String(), nullable=False),
        sa.Column("ref_id", _STR(), nullable=False),
        sa.ForeignKeyConstraint(
            ["axiom_id"], ["template_axioms.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("axiom_id", "ref_id"),
    )
    op.create_index(
        op.f("ix_template_axiom_refs_ref_id"), "template_axiom_refs", ["ref_id"]
    )


def downgrade() -> None:
    op.drop_table("template_axiom_refs")
    op.drop_table("template_axioms")
    op.drop_table("template_edges")
    op.drop_table("template_attributes")
    op.drop_table("template_components")
    op.drop_table("template_pack_dependencies")
    op.drop_table("template_packs")
