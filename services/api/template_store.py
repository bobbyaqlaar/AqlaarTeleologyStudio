"""Postgres store for template packs — the only writer of template_* tables.

Design: .agent-rfc/designs/template-component-model-s1.md

- save_pack validates the pack against its stored dependencies AND re-validates
  every stored pack that depends on it, then replaces the pack's rows in one
  transaction. An identical replay is a no-op; a stale expected_version is
  rejected.
- delete_component removes a component (and its attributes) through the same
  save path, so a component still referenced by an edge or axiom is refused by
  the verdict that guards every save; the delete and its audit event commit
  together.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict
from sqlmodel import Session, delete, select

from audit import Actor, record_audit
from db import now_iso
from db_models import (
    TemplateAttributeRow,
    TemplateAxiomRefRow,
    TemplateAxiomRow,
    TemplateComponentRow,
    TemplateEdgeRow,
    TemplatePackDependencyRow,
    TemplatePackRow,
)
from services.templates.axioms import axiom_refs, render_plain_language
from services.templates.model import Attribute, Axiom, Component, Edge, Pack
from services.templates.pack_file import content_json
from services.templates.tracing import set_attributes, template_span
from services.templates.validate import PackIssue, validate_pack


class PackInvalid(Exception):
    def __init__(self, issues: Iterable[PackIssue]) -> None:
        self.issues = list(issues)
        super().__init__("; ".join(str(issue) for issue in self.issues))


class StalePackVersion(Exception):
    def __init__(self, pack_id: str, expected: int | None, actual: int) -> None:
        self.pack_id, self.expected, self.actual = pack_id, expected, actual
        super().__init__(
            f"pack '{pack_id}' is at version {actual}; save expected {expected}"
        )


class SaveResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    """The store's own verdict on a save: the pack as stored, and whether this
    call wrote anything (False = identical content was already stored)."""

    pack: Pack
    written: bool

    @property
    def version(self) -> int:
        return self.pack.version


def _hash(pack: Pack) -> str:
    return hashlib.sha256(content_json(pack).encode("utf-8")).hexdigest()


# ── read ─────────────────────────────────────────────────────────────────────


def load_pack(session: Session, pack_id: str, *, lock: bool = False) -> Pack | None:
    """The stored pack. With `lock`, a save of it waits until this transaction
    ends, and one that is running is waited for, so no pack is read half saved."""
    row = session.get(
        TemplatePackRow, pack_id, with_for_update={"read": True} if lock else None
    )
    if row is None:
        return None
    deps = session.exec(
        select(TemplatePackDependencyRow.depends_on).where(
            TemplatePackDependencyRow.pack_id == pack_id
        )
    ).all()
    components = session.exec(
        select(TemplateComponentRow).where(TemplateComponentRow.pack_id == pack_id)
    ).all()
    attributes = session.exec(
        select(TemplateAttributeRow).where(TemplateAttributeRow.pack_id == pack_id)
    ).all()
    edges = session.exec(
        select(TemplateEdgeRow).where(TemplateEdgeRow.pack_id == pack_id)
    ).all()
    axioms = session.exec(
        select(TemplateAxiomRow).where(TemplateAxiomRow.pack_id == pack_id)
    ).all()
    return Pack(
        id=row.id,
        name=row.name,
        layer=row.layer,
        version=row.version,
        status=row.status,
        source=row.source,
        source_version=row.source_version,
        licence=row.licence,
        licence_verified_at=row.licence_verified_at,
        mapping_draft=row.mapping_draft,
        attribution=row.attribution,
        dependencies=sorted(deps),
        components=[
            Component(
                id=c.id,
                pattern=c.pattern,
                key=c.key,
                label=c.label,
                definition=c.definition,
                args=dict(c.args or {}),
                source_ref=c.source_ref,
            )
            for c in sorted(components, key=lambda c: c.id)
        ],
        attributes=[
            Attribute(
                id=a.id,
                component_id=a.component_id,
                key=a.key,
                label=a.label,
                datatype=a.datatype,
                definition=a.definition,
                unit=a.unit,
                is_key=a.is_key,
                min_cardinality=a.min_cardinality,
                max_cardinality=a.max_cardinality,
            )
            for a in sorted(attributes, key=lambda a: a.id)
        ],
        edges=[
            Edge(
                id=e.id,
                pattern=e.pattern,
                from_id=e.from_id,
                to_id=e.to_id,
                label=e.label,
                args=dict(e.args or {}),
                source_ref=e.source_ref,
            )
            for e in sorted(edges, key=lambda e: e.id)
        ],
        axioms=[
            Axiom(
                id=x.id,
                form=x.form,
                anchor_id=x.anchor_id,
                pattern=x.pattern,
                args=dict(x.args or {}),
                turtle=x.turtle,
                plain_language=x.plain_language,
                status=x.status,
                source_ref=x.source_ref,
            )
            for x in sorted(axioms, key=lambda x: x.id)
        ],
    )


def stored_version(session: Session, pack_id: str) -> int | None:
    """Current stored version of a pack, or None if it is not stored."""
    row = session.get(TemplatePackRow, pack_id)
    return None if row is None else row.version


def load_with_dependencies(
    session: Session, pack_id: str, *, lock: bool = False
) -> tuple[Pack | None, list[Pack]]:
    """The pack plus the transitive closure of its dependencies."""
    pack = load_pack(session, pack_id, lock=lock)
    if pack is None:
        return None, []
    return pack, _closure(session, pack.dependencies, lock=lock)


def _closure(
    session: Session, dependency_ids: Iterable[str], *, lock: bool = False
) -> list[Pack]:
    found: dict[str, Pack] = {}
    pending = list(dependency_ids)
    while pending:
        dep_id = pending.pop()
        if dep_id in found:
            continue
        dep = load_pack(session, dep_id, lock=lock)
        if dep is None:
            continue  # validate_pack reports dependency_missing
        found[dep_id] = dep
        pending.extend(dep.dependencies)
    return [found[k] for k in sorted(found)]


# ── write ────────────────────────────────────────────────────────────────────


def save_pack(
    session: Session,
    pack: Pack,
    actor: Actor,
    expected_version: int | None = None,
) -> SaveResult:
    """Validate and persist in one transaction. Returns the stored pack and
    whether anything was written.

    On any failure the transaction is rolled back (releasing the row lock) and
    nothing is written.
    """
    with template_span(
        "save_pack",
        role="template-store",
        pack_id=pack.id,
        expected_version=expected_version,
    ) as span:
        try:
            stored = _save(session, pack, actor, expected_version)
            session.commit()
        except Exception:
            session.rollback()
            raise
        set_attributes(span, written=stored.written, version=stored.version)
        return stored


def _save(
    session: Session,
    pack: Pack,
    actor: Actor,
    expected_version: int | None,
) -> SaveResult:
    """Validate and stage the write (no commit).

    - New pack: expected_version must be None or 0; stored as version 1.
    - Existing pack with identical content: no write, returns the stored pack.
    - Existing pack with changed content: expected_version must equal the
      stored version; stored as version + 1.
    """
    # Row lock: two concurrent saves of one pack cannot both pass the version
    # check. (Two concurrent *creates* collide on the primary key instead.)
    existing = session.get(TemplatePackRow, pack.id, with_for_update=True)
    content_hash = _hash(pack)

    if existing is not None and existing.content_hash == content_hash:
        stored = load_pack(session, pack.id)
        if stored is None:  # pragma: no cover — the row was just read under lock
            raise KeyError(pack.id)
        return SaveResult(pack=stored, written=False)
    if existing is None:
        if expected_version not in (None, 0):
            raise StalePackVersion(pack.id, expected_version, 0)
        new_version = 1
    else:
        if expected_version != existing.version:
            raise StalePackVersion(pack.id, expected_version, existing.version)
        new_version = existing.version + 1

    dependencies = _closure(session, pack.dependencies)
    issues = validate_pack(pack, dependencies)
    if any(pack.id in dep.dependencies for dep in dependencies):
        issues.append(
            PackIssue(
                code="dependency_cycle",
                element_id=pack.id,
                message="a stored dependency (directly or transitively) already depends on this pack",
            )
        )
    issues.extend(_foreign_id_issues(session, pack))
    issues.extend(_dependent_issues(session, pack))
    if issues:
        raise PackInvalid(issues)

    labels = {c.id: c.label for c in pack.components}
    labels.update({a.id: a.label for a in pack.attributes})
    labels.update({e.id: e.label or e.id for e in pack.edges})
    for dep in dependencies:
        labels.update({c.id: c.label for c in dep.components})

    stored = pack.model_copy(
        update={
            "version": new_version,
            "axioms": [
                x.model_copy(
                    update={
                        "plain_language": render_plain_language(x, labels.get)
                        or x.plain_language
                    }
                )
                for x in pack.axioms
            ],
        }
    )
    timestamp = now_iso()
    _replace_rows(session, stored, content_hash, existing, timestamp)
    record_audit(
        session,
        actor,
        action="template.pack_saved",
        artefact_type="template_pack",
        artefact_id=pack.id,
        detail={
            "version": new_version,
            "components": len(pack.components),
            "attributes": len(pack.attributes),
            "edges": len(pack.edges),
            "axioms": len(pack.axioms),
        },
    )
    return SaveResult(pack=stored, written=True)


def _foreign_id_issues(session: Session, pack: Pack) -> list[PackIssue]:
    """Element ids are primary keys across all packs: report a collision with
    another pack as an issue instead of letting the insert fail."""
    ids = pack.element_ids()
    if not ids:
        return []
    issues: list[PackIssue] = []
    for row_type in (
        TemplateComponentRow,
        TemplateAttributeRow,
        TemplateEdgeRow,
        TemplateAxiomRow,
    ):
        taken = session.exec(
            select(row_type.id, row_type.pack_id).where(
                row_type.id.in_(sorted(ids)), row_type.pack_id != pack.id
            )
        ).all()
        for element_id, owner in taken:
            issues.append(
                PackIssue(
                    code="duplicate_id",
                    element_id=element_id,
                    message=f"element id is already used in pack '{owner}'",
                )
            )
    return issues


def _dependent_issues(session: Session, pack: Pack) -> list[PackIssue]:
    """Re-validate stored packs that depend on this pack against the new content."""
    dependent_ids = session.exec(
        select(TemplatePackDependencyRow.pack_id).where(
            TemplatePackDependencyRow.depends_on == pack.id
        )
    ).all()
    issues: list[PackIssue] = []
    for dependent_id in sorted(set(dependent_ids)):
        dependent = load_pack(session, dependent_id)
        if dependent is None:
            continue
        deps = [d for d in _closure(session, dependent.dependencies) if d.id != pack.id]
        deps.append(pack)
        for issue in validate_pack(dependent, deps):
            issues.append(
                PackIssue(
                    code=issue.code,
                    element_id=issue.element_id,
                    message=f"dependent pack '{dependent_id}' would break: {issue.message}",
                )
            )
    return issues


def _replace_rows(
    session: Session,
    pack: Pack,
    content_hash: str,
    existing: TemplatePackRow | None,
    timestamp: str,
) -> None:
    pack_id = pack.id
    axiom_ids = select(TemplateAxiomRow.id).where(TemplateAxiomRow.pack_id == pack_id)
    session.execute(
        delete(TemplateAxiomRefRow).where(TemplateAxiomRefRow.axiom_id.in_(axiom_ids))
    )
    for table in (
        TemplateAxiomRow,
        TemplateEdgeRow,
        TemplateAttributeRow,
        TemplateComponentRow,
        TemplatePackDependencyRow,
    ):
        session.execute(delete(table).where(table.pack_id == pack_id))

    if existing is None:
        existing = TemplatePackRow(
            id=pack_id,
            name=pack.name,
            layer=pack.layer,
            content_hash=content_hash,
            created_at=timestamp,
            updated_at=timestamp,
        )
    existing.name = pack.name
    existing.layer = pack.layer
    existing.version = pack.version
    existing.status = pack.status
    existing.source = pack.source
    existing.source_version = pack.source_version
    existing.licence = pack.licence
    existing.licence_verified_at = pack.licence_verified_at
    existing.mapping_draft = pack.mapping_draft
    existing.attribution = pack.attribution
    existing.content_hash = content_hash
    existing.updated_at = timestamp
    session.add(existing)
    session.flush()

    for dep_id in sorted(set(pack.dependencies)):
        session.add(TemplatePackDependencyRow(pack_id=pack_id, depends_on=dep_id))
    for c in pack.components:
        session.add(
            TemplateComponentRow(
                id=c.id,
                pack_id=pack_id,
                pattern=c.pattern,
                key=c.key,
                label=c.label,
                definition=c.definition,
                args=c.args,
                source_ref=c.source_ref,
            )
        )
    session.flush()
    for a in pack.attributes:
        session.add(
            TemplateAttributeRow(
                id=a.id,
                pack_id=pack_id,
                component_id=a.component_id,
                key=a.key,
                label=a.label,
                datatype=a.datatype,
                definition=a.definition,
                unit=a.unit,
                is_key=a.is_key,
                min_cardinality=a.min_cardinality,
                max_cardinality=a.max_cardinality,
            )
        )
    for e in pack.edges:
        session.add(
            TemplateEdgeRow(
                id=e.id,
                pack_id=pack_id,
                pattern=e.pattern,
                from_id=e.from_id,
                to_id=e.to_id,
                label=e.label,
                args=e.args,
                source_ref=e.source_ref,
            )
        )
    for x in pack.axioms:
        session.add(
            TemplateAxiomRow(
                id=x.id,
                pack_id=pack_id,
                anchor_id=x.anchor_id,
                form=x.form,
                pattern=x.pattern,
                args=x.args,
                turtle=x.turtle,
                plain_language=x.plain_language,
                status=x.status,
                source_ref=x.source_ref,
            )
        )
    session.flush()
    for x in pack.axioms:
        for ref_id in sorted(axiom_refs(x)):
            session.add(TemplateAxiomRefRow(axiom_id=x.id, ref_id=ref_id))
    session.flush()


def delete_component(
    session: Session,
    pack_id: str,
    component_id: str,
    actor: Actor,
    expected_version: int,
) -> SaveResult:
    """Remove a component and its attributes.

    Refused with PackInvalid while any edge or axiom — in this pack or in a
    stored dependent pack — still references it: the trimmed pack goes through
    the same validate_pack verdict as every save, whose issues name the
    referencing elements (dangling_endpoint / axiom_dangling_ref).
    """
    pack = load_pack(session, pack_id)
    if pack is None:
        raise KeyError(pack_id)
    if component_id not in {c.id for c in pack.components}:
        raise KeyError(component_id)
    trimmed = pack.model_copy(
        update={
            "components": [c for c in pack.components if c.id != component_id],
            "attributes": [
                a for a in pack.attributes if a.component_id != component_id
            ],
        }
    )
    with template_span(
        "delete_component",
        role="template-store",
        pack_id=pack_id,
        component_id=component_id,
    ):
        try:
            stored = _save(session, trimmed, actor, expected_version)
            record_audit(
                session,
                actor,
                action="template.component_deleted",
                artefact_type="template_component",
                artefact_id=component_id,
                detail={"packId": pack_id, "version": stored.version},
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
        return stored
