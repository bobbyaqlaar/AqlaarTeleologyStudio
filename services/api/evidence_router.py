"""Evidence endpoints: upload a file, list snapshots, read conformance.

Slice 1 of `.agent-rfc/designs/pb-083-evidence-architecture.md`. Read-only
beyond the upload: there is no accept, reject, defer or merge here, because an
accepted finding has to become a versioned, audited draft change (PB-056,
PB-061, PB-081) and none of those exists yet.

Findings are computed on read rather than stored. A stored finding would go
stale the moment the process is edited, and there is nowhere for a decision
about one to live until the triage ground is built.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import select

from audit import Actor, ActorDep, record_audit
from bpmn_utils import extract_tasks
from db import get_session, now_iso
from db_models import (
    EngagementRow,
    EvidenceEventRow,
    EvidenceSnapshotRow,
    ProcessStateRow,
)
from evidence_conformance import ConformanceFinding, conformance_findings
from evidence_event_log import EventLogError, parse_event_log
from membership import gate_engagement_access
from scope import require_consultant
from stream_ids import validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/evidence",
    tags=["evidence"],
    dependencies=[Depends(gate_engagement_access)],
)


class EventLogUploadRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    stream_type: str = Field(alias="streamType")
    filename: str
    csv: str


class SnapshotModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    contract_version: str = Field(alias="contractVersion")
    source_kind: str = Field(alias="sourceKind")
    source_system: str = Field(alias="sourceSystem")
    source_name: str = Field(alias="sourceName")
    extract_id: str = Field(alias="extractId")
    extracted_at: str = Field(alias="extractedAt")
    extracted_by: str = Field(alias="extractedBy")
    summary: dict = Field(default_factory=dict)
    created_at: str = Field(alias="createdAt")


class FindingsResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    snapshot_id: str = Field(alias="snapshotId")
    stream_type: str = Field(alias="streamType")
    #: False when there was nothing to compare against. Not the same as no
    #: findings, and never reported as every step missing.
    compared: bool
    reason: str | None = None
    findings: list[ConformanceFinding] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


def _to_snapshot(row: EvidenceSnapshotRow) -> SnapshotModel:
    return SnapshotModel(
        id=row.id,
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        contract_version=row.contract_version,
        source_kind=row.source_kind,
        source_system=row.source_system,
        source_name=row.source_name,
        extract_id=row.extract_id,
        extracted_at=row.extracted_at,
        extracted_by=row.extracted_by,
        summary=dict(row.summary or {}),
        created_at=row.created_at,
    )


def _engagement_or_404(session, engagement_id: str) -> EngagementRow:
    row = session.get(EngagementRow, engagement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Engagement not found")
    return row


@router.post("/{engagement_id}/event-log", response_model=SnapshotModel)
def upload_event_log(
    engagement_id: str,
    payload: EventLogUploadRequest,
    actor: Actor = ActorDep,
) -> SnapshotModel:
    """Store one event-log CSV as an Evidence v1 snapshot.

    A file that cannot be read stores nothing: the adapter refuses before any
    row is written, and the refusal names the row and the rule.
    """
    require_consultant(actor, "Only consultants may upload evidence")
    validate_stream_or_custom(payload.stream_type)

    try:
        document = parse_event_log(
            payload.csv,
            source_name=payload.filename,
            extracted_by=actor.id,
        )
    except EventLogError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    snapshot_id = f"ev-{uuid.uuid4().hex[:12]}"
    with get_session() as session:
        _engagement_or_404(session, engagement_id)
        row = EvidenceSnapshotRow(
            id=snapshot_id,
            engagement_id=engagement_id,
            stream_type=payload.stream_type,
            contract_version=document.contract_version,
            source_kind=document.source_kind,
            source_system=document.source_system,
            source_name=document.source_name,
            extract_id=document.extract_id,
            extracted_at=document.extracted_at,
            extracted_by=document.extracted_by,
            summary=document.summary(),
            created_at=now_iso(),
        )
        session.add(row)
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
        record_audit(
            session,
            actor,
            action="evidence.uploaded",
            artefact_type="evidence_snapshot",
            artefact_id=snapshot_id,
            engagement_id=engagement_id,
            detail={
                "streamType": payload.stream_type,
                "sourceSystem": document.source_system,
                "sourceName": document.source_name,
                "extractId": document.extract_id,
                **document.summary(),
            },
        )
        session.commit()
        session.refresh(row)
        return _to_snapshot(row)


@router.get("/{engagement_id}", response_model=list[SnapshotModel])
def list_snapshots(engagement_id: str, actor: Actor = ActorDep) -> list[SnapshotModel]:
    del actor  # membership gate only; any participant may read
    with get_session() as session:
        _engagement_or_404(session, engagement_id)
        rows = session.exec(
            select(EvidenceSnapshotRow)
            .where(EvidenceSnapshotRow.engagement_id == engagement_id)
            # id breaks the tie, so two uploads in the same instant still
            # come back in a stable order.
            .order_by(
                EvidenceSnapshotRow.created_at.desc(),
                EvidenceSnapshotRow.id.desc(),
            )
        ).all()
        return [_to_snapshot(row) for row in rows]


@router.get(
    "/{engagement_id}/{snapshot_id}/findings", response_model=FindingsResultModel
)
def snapshot_findings(
    engagement_id: str, snapshot_id: str, actor: Actor = ActorDep
) -> FindingsResultModel:
    """Deterministic conformance for one snapshot against its stream's process."""
    del actor  # membership gate only; any participant may read
    with get_session() as session:
        _engagement_or_404(session, engagement_id)
        snapshot = session.get(EvidenceSnapshotRow, snapshot_id)
        if not snapshot or snapshot.engagement_id != engagement_id:
            raise HTTPException(status_code=404, detail="Evidence snapshot not found")

        state = session.get(ProcessStateRow, (engagement_id, snapshot.stream_type))
        if state is None:
            return FindingsResultModel(
                snapshot_id=snapshot_id,
                stream_type=snapshot.stream_type,
                compared=False,
                reason=(
                    "No process is stored for this stream, so there is nothing to "
                    "compare the evidence against."
                ),
                findings=[],
                summary={},
            )

        activities: list[str] = []
        seen: set[str] = set()
        for row in session.exec(
            select(EvidenceEventRow)
            .where(EvidenceEventRow.snapshot_id == snapshot_id)
            .order_by(EvidenceEventRow.id)
        ).all():
            if row.activity not in seen:
                seen.add(row.activity)
                activities.append(row.activity)

        steps = extract_tasks(state.bpmn_xml)

    findings = conformance_findings(activities, steps)
    summary: dict[str, int] = {
        "confirms": 0,
        "missing_in_template": 0,
        "missing_in_system": 0,
    }
    for finding in findings:
        summary[finding.finding_type] += 1

    return FindingsResultModel(
        snapshot_id=snapshot_id,
        stream_type=snapshot.stream_type,
        compared=True,
        reason=None,
        findings=findings,
        summary=summary,
    )
