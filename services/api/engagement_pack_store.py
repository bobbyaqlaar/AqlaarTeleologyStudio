"""Template packs cloned into engagements — the only writer of those tables.

A clone is a copy with lineage: each row names the template element it came from
and its pack row the template's version, licence and attribution. The template
can change afterwards; the clone does not.

Nothing here commits. The caller locks the engagement first, so two clones, or a
clone and a removal, run one after the other.

Design: .agent-rfc/designs/pb-140-clone-pack.md
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlmodel import Session, func, insert, select

from audit import Actor, record_audit
from db import now_iso
from db_models import (
    EngagementAttributeRow,
    EngagementAxiomRow,
    EngagementComponentRow,
    EngagementEdgeRow,
    EngagementPackRow,
)
from services.templates.clone import clone_id, clone_of
from services.templates.model import Attribute, Axiom, Component, Edge, Pack
from services.templates.publish_gate import publish_refusals
from services.templates.tracing import set_attributes, template_span
from template_store import load_with_dependencies

# The parts of a pack, as Pack names them, and the table each is copied to.
PARTS = {
    "components": EngagementComponentRow,
    "attributes": EngagementAttributeRow,
    "edges": EngagementEdgeRow,
    "axioms": EngagementAxiomRow,
}


class PackRefused(Exception):
    """Nothing was written. `reasons` holds every one that applies."""

    def __init__(self, reasons: list[str]) -> None:
        self.reasons = reasons
        super().__init__("; ".join(reasons))


_CAMEL = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ClonedPack(BaseModel):
    model_config = _CAMEL

    id: str
    engagement_id: str
    pack_id: str
    pack_version: int
    name: str
    layer: str
    source: str | None
    source_version: str | None
    licence: str | None
    licence_verified_at: str | None
    attribution: str | None
    dependencies: list[str]
    cloned_by: str
    cloned_by_name: str
    cloned_at: str
    component_count: int
    attribute_count: int
    edge_count: int
    axiom_count: int


class ClonedComponent(Component):
    model_config = _CAMEL

    derived_from: str


class ClonedAttribute(Attribute):
    model_config = _CAMEL

    derived_from: str


class ClonedEdge(Edge):
    model_config = _CAMEL

    derived_from: str


class ClonedAxiom(Axiom):
    model_config = _CAMEL

    derived_from: str


class ClonedPackContent(ClonedPack):
    components: list[ClonedComponent]
    attributes: list[ClonedAttribute]
    edges: list[ClonedEdge]
    axioms: list[ClonedAxiom]


# ── read ─────────────────────────────────────────────────────────────────────


def _pack_rows(session: Session, engagement_id: str) -> list[EngagementPackRow]:
    return list(
        session.exec(
            select(EngagementPackRow)
            .where(EngagementPackRow.engagement_id == engagement_id)
            .order_by(EngagementPackRow.cloned_at, EngagementPackRow.id)
        ).all()
    )


def _summaries(session: Session, rows: list[EngagementPackRow]) -> list[ClonedPack]:
    counts: dict[str, dict[str, int]] = {row.id: {} for row in rows}
    for part, table in PARTS.items():
        found = session.exec(
            select(table.engagement_pack_id, func.count())
            .where(table.engagement_pack_id.in_(list(counts)))
            .group_by(table.engagement_pack_id)
        ).all()
        held = dict(found)
        for pack_row_id, of_pack in counts.items():
            of_pack[f"{part[:-1]}_count"] = held.get(pack_row_id, 0)
    return [ClonedPack(**row.model_dump(), **counts[row.id]) for row in rows]


def cloned_packs(session: Session, engagement_id: str) -> list[ClonedPack]:
    return _summaries(session, _pack_rows(session, engagement_id))


def cloned_pack(
    session: Session, engagement_id: str, pack_id: str
) -> ClonedPackContent | None:
    row = session.get(EngagementPackRow, clone_id(engagement_id, pack_id))
    if row is None:
        return None
    (summary,) = _summaries(session, [row])
    content: dict[str, Any] = {
        part: [
            element.model_dump()
            for element in session.exec(
                select(table)
                .where(table.engagement_pack_id == row.id)
                .order_by(table.id)
            ).all()
        ]
        for part, table in PARTS.items()
    }
    return ClonedPackContent(**summary.model_dump(), **content)


# ── write ────────────────────────────────────────────────────────────────────


def clone_pack(
    session: Session, engagement_id: str, pack_id: str, actor: Actor
) -> list[ClonedPack] | None:
    """Copy the pack, and the packs it depends on that are not here yet.

    Returns the packs that were copied, the requested one first, or None when
    there is no such template pack. Raises PackRefused before any write.
    """
    with template_span(
        "clone_pack",
        role="engagement-pack-store",
        pack_id=pack_id,
        engagement_id=engagement_id,
    ) as span:
        pack, dependencies = load_with_dependencies(session, pack_id, lock=True)
        if pack is None:
            return None
        here = {row.pack_id: row for row in _pack_rows(session, engagement_id)}
        reasons = _refusals(pack, dependencies, here)
        if reasons:
            raise PackRefused(reasons)
        rows = [
            _copy(session, engagement_id, template, actor, requested=pack_id)
            for template in (pack, *dependencies)
            if template.id not in here
        ]
        copied = _summaries(session, rows)
        set_attributes(
            span,
            packs=len(copied),
            components=sum(summary.component_count for summary in copied),
        )
        return copied


def _refusals(
    pack: Pack, dependencies: list[Pack], here: dict[str, EngagementPackRow]
) -> list[str]:
    reasons = []
    if pack.id in here:
        there = here[pack.id]
        reasons.append(
            f"{pack.id} version {there.pack_version} is already cloned, "
            f"by {there.cloned_by_name} on {there.cloned_at[:10]}"
        )
    reasons.extend(publish_refusals(pack))
    for needed in dependencies:
        if needed.id in here and here[needed.id].pack_version != needed.version:
            reasons.append(
                f"{pack.id} needs {needed.id} version {needed.version}, and version "
                f"{here[needed.id].pack_version} is already cloned"
            )
        reasons.extend(f"{needed.id}: {why}" for why in publish_refusals(needed))
    return reasons


def _copy(
    session: Session, engagement_id: str, pack: Pack, actor: Actor, *, requested: str
) -> EngagementPackRow:
    clone = clone_of(pack, engagement_id)
    row = EngagementPackRow(
        id=clone.id,
        engagement_id=engagement_id,
        pack_id=pack.id,
        pack_version=pack.version,
        name=pack.name,
        layer=pack.layer,
        source=pack.source,
        source_version=pack.source_version,
        licence=pack.licence,
        licence_verified_at=pack.licence_verified_at,
        attribution=pack.attribution,
        dependencies=pack.dependencies,
        cloned_by=actor.id,
        cloned_by_name=actor.name,
        cloned_at=now_iso(),
    )
    session.add(row)
    session.flush()
    for part, table in PARTS.items():
        values = [
            {
                **copy.model_dump(),
                "engagement_pack_id": row.id,
                "derived_from": original.id,
            }
            for original, copy in zip(
                getattr(pack, part), getattr(clone, part), strict=True
            )
        ]
        if values:
            session.execute(insert(table), values)
    record_audit(
        session,
        actor,
        action="pack.cloned",
        artefact_type="engagement_pack",
        artefact_id=row.id,
        engagement_id=engagement_id,
        detail={
            "packId": pack.id,
            "version": pack.version,
            "requested": requested,
            **{part: len(getattr(pack, part)) for part in PARTS},
        },
    )
    return row


def remove_pack(
    session: Session, engagement_id: str, pack_id: str, actor: Actor
) -> bool:
    """Remove one cloned pack and its elements. False when it is not here.

    Raises PackRefused while another cloned pack depends on it.
    """
    with template_span(
        "remove_clone",
        role="engagement-pack-store",
        pack_id=pack_id,
        engagement_id=engagement_id,
    ):
        here = {row.pack_id: row for row in _pack_rows(session, engagement_id)}
        row = here.get(pack_id)
        if row is None:
            return False
        dependents = sorted(p for p, r in here.items() if pack_id in r.dependencies)
        if dependents:
            raise PackRefused(
                [f"{dependent} depends on it" for dependent in dependents]
            )
        record_audit(
            session,
            actor,
            action="pack.removed",
            artefact_type="engagement_pack",
            artefact_id=row.id,
            engagement_id=engagement_id,
            detail={"packId": pack_id, "version": row.pack_version},
        )
        session.delete(row)  # its elements go by cascade
        return True
