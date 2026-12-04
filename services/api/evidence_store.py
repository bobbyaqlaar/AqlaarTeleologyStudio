"""Writing and finding evidence snapshots.

Both the evidence router and the connectors router store snapshots, and an
API snapshot must record its provenance exactly as a file one does. That only
stays true if there is one path, so it lives here rather than in either
router.
"""

from __future__ import annotations

import uuid

from audit import Actor, record_audit
from db_models import (
    EvidenceEventRow,
    EvidenceMetricRow,
    EvidenceSampleRow,
    EvidenceSchemaFieldRow,
    EvidenceSnapshotRow,
)
from db import now_iso
from evidence_contract import EvidenceDocument, EvidenceSchemaField
from sqlmodel import select


def store_document(
    session,
    document: EvidenceDocument,
    *,
    engagement_id: str,
    stream_type: str | None,
    actor: Actor,
) -> str:
    """Write one snapshot and the rows of whichever sections it carries.

    Returns the new snapshot id. Does not commit: the caller decides what
    else belongs in the same transaction.
    """
    snapshot_id = f"ev-{uuid.uuid4().hex[:12]}"
    summary = document.summary()
    session.add(
        EvidenceSnapshotRow(
            id=snapshot_id,
            engagement_id=engagement_id,
            stream_type=stream_type,
            contract_version=document.contract_version,
            redaction=document.redaction,
            source_kind=document.source_kind,
            source_system=document.source_system,
            source_name=document.source_name,
            extract_id=document.extract_id,
            extracted_at=document.extracted_at,
            extracted_by=document.extracted_by,
            summary=summary,
            created_at=now_iso(),
        )
    )
    session.flush()

    for event in document.events:
        session.add(
            EvidenceEventRow(
                snapshot_id=snapshot_id,
                case_key=event.case_key,
                activity=event.activity,
                occurred_at=event.occurred_at,
                ordinal=event.ordinal,
            )
        )
    for metric in document.metrics:
        session.add(
            EvidenceMetricRow(
                snapshot_id=snapshot_id,
                name=metric.name,
                value=metric.value,
                unit=metric.unit,
                period_start=metric.period_start,
                period_end=metric.period_end,
            )
        )
    for field in document.schema_fields:
        session.add(
            EvidenceSchemaFieldRow(
                snapshot_id=snapshot_id,
                object_name=field.object_name,
                field_name=field.field_name,
                data_type=field.data_type,
                nullable=field.nullable,
                relates_to=field.relates_to,
                example_value=field.example_value,
            )
        )
    for sample in document.samples:
        session.add(
            EvidenceSampleRow(
                snapshot_id=snapshot_id,
                object_name=sample.object_name,
                ordinal=sample.ordinal,
                values=dict(sample.values),
            )
        )

    record_audit(
        session,
        actor,
        action="evidence.uploaded"
        if document.source_kind == "file"
        else "evidence.extracted",
        artefact_type="evidence_snapshot",
        artefact_id=snapshot_id,
        engagement_id=engagement_id,
        detail={
            "streamType": stream_type,
            "sourceKind": document.source_kind,
            "sourceSystem": document.source_system,
            "sourceName": document.source_name,
            "extractId": document.extract_id,
            "contractVersion": document.contract_version,
            "redaction": document.redaction,
            **summary,
        },
    )
    return snapshot_id


def snapshot_in_engagement(
    session, engagement_id: str, snapshot_id: str
) -> EvidenceSnapshotRow | None:
    """The snapshot, only if it belongs to this engagement."""
    snapshot = session.get(EvidenceSnapshotRow, snapshot_id)
    if not snapshot or snapshot.engagement_id != engagement_id:
        return None
    return snapshot


def latest_snapshot(
    session,
    engagement_id: str,
    *,
    source_system: str,
    stream_type: str | None,
) -> EvidenceSnapshotRow | None:
    """The most recent snapshot from this system for this stream."""
    query = select(EvidenceSnapshotRow).where(
        EvidenceSnapshotRow.engagement_id == engagement_id,
        EvidenceSnapshotRow.source_system == source_system,
    )
    if stream_type is not None:
        query = query.where(EvidenceSnapshotRow.stream_type == stream_type)
    rows = session.exec(
        query.order_by(
            EvidenceSnapshotRow.created_at.desc(), EvidenceSnapshotRow.id.desc()
        )
    ).all()
    return rows[0] if rows else None


def schema_index(
    session, snapshot_id: str
) -> dict[tuple[str, str], EvidenceSchemaField]:
    """This snapshot's schema, keyed by (object, field), both lowercased.

    Lowercased because a mapping was typed by a consultant and a system's
    own casing is its own business; the match is on identity, not spelling.
    """
    index: dict[tuple[str, str], EvidenceSchemaField] = {}
    for row in session.exec(
        select(EvidenceSchemaFieldRow).where(
            EvidenceSchemaFieldRow.snapshot_id == snapshot_id
        )
    ).all():
        key = (row.object_name.strip().lower(), row.field_name.strip().lower())
        index.setdefault(
            key,
            EvidenceSchemaField(
                object_name=row.object_name,
                field_name=row.field_name,
                data_type=row.data_type,
                nullable=row.nullable,
                relates_to=row.relates_to,
                example_value=row.example_value,
            ),
        )
    return index
