"""Evidence endpoints: upload a file, list snapshots, read one, read conformance.

Slices 1 and 2 of `.agent-rfc/designs/pb-083-evidence-architecture.md`.
Read-only beyond the uploads: there is no accept, reject, defer or merge here,
because an accepted finding has to become a versioned, audited draft change
(PB-056, PB-061, PB-081) and none of those exists yet.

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
    EvidenceMetricRow,
    EvidenceSampleRow,
    EvidenceSchemaFieldRow,
    EvidenceSnapshotRow,
    ProcessStateRow,
)
from evidence_conformance import ConformanceFinding, conformance_findings
from evidence_contract import (
    EvidenceDocument,
    EvidenceEvent,
    EvidenceMetric,
    EvidenceSample,
    EvidenceSchemaField,
)
from evidence_event_log import parse_event_log
from evidence_kpi import parse_kpi_export
from evidence_samples import parse_record_samples
from evidence_schema import parse_schema_export
from evidence_tabular import EvidenceFileError
from evidence_xes import parse_xes
from membership import gate_engagement_access
from scope import require_consultant
from stream_ids import validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/evidence",
    tags=["evidence"],
    dependencies=[Depends(gate_engagement_access)],
)


class _FileUpload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    filename: str


class StreamFileUpload(_FileUpload):
    """A file about one value stream: an event log or a KPI export."""

    stream_type: str = Field(alias="streamType")


class EventLogUploadRequest(StreamFileUpload):
    csv: str


class XesUploadRequest(StreamFileUpload):
    xes: str


class KpiUploadRequest(StreamFileUpload):
    csv: str


class SchemaUploadRequest(_FileUpload):
    """A data dictionary describes the client's systems, not one stream."""

    stream_type: str | None = Field(default=None, alias="streamType")
    csv: str


class SamplesUploadRequest(_FileUpload):
    stream_type: str | None = Field(default=None, alias="streamType")
    csv: str
    #: Required. The server does not inspect the file, so storing samples
    #: rests on this declaration and records who made it.
    redaction_declared: bool = Field(default=False, alias="redactionDeclared")


class SnapshotModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str | None = Field(default=None, alias="streamType")
    contract_version: str = Field(alias="contractVersion")
    source_kind: str = Field(alias="sourceKind")
    source_system: str = Field(alias="sourceSystem")
    source_name: str = Field(alias="sourceName")
    extract_id: str = Field(alias="extractId")
    extracted_at: str = Field(alias="extractedAt")
    extracted_by: str = Field(alias="extractedBy")
    #: "declared_by_uploader", or absent. Never a verified value.
    redaction: str | None = None
    summary: dict = Field(default_factory=dict)
    created_at: str = Field(alias="createdAt")


class SnapshotDocumentModel(SnapshotModel):
    """A snapshot with the sections it actually carries."""

    events: list[EvidenceEvent] = Field(default_factory=list)
    metrics: list[EvidenceMetric] = Field(default_factory=list)
    schema_fields: list[EvidenceSchemaField] = Field(
        default_factory=list, alias="schemaFields"
    )
    samples: list[EvidenceSample] = Field(default_factory=list)


class FindingsResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    snapshot_id: str = Field(alias="snapshotId")
    stream_type: str | None = Field(default=None, alias="streamType")
    #: False when there was nothing to compare. Not the same as no findings,
    #: and never reported as every step missing.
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
        redaction=row.redaction,
        summary=dict(row.summary or {}),
        created_at=row.created_at,
    )


def _engagement_or_404(session, engagement_id: str) -> EngagementRow:
    row = session.get(EngagementRow, engagement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Engagement not found")
    return row


def _snapshot_or_404(session, engagement_id: str, snapshot_id: str):
    snapshot = session.get(EvidenceSnapshotRow, snapshot_id)
    if not snapshot or snapshot.engagement_id != engagement_id:
        raise HTTPException(status_code=404, detail="Evidence snapshot not found")
    return snapshot


def _store(
    document: EvidenceDocument,
    *,
    engagement_id: str,
    stream_type: str | None,
    actor: Actor,
) -> SnapshotModel:
    """Write one snapshot and the rows of whichever sections it carries.

    One path for every adapter, so a new file kind cannot quietly store its
    provenance differently from the others.
    """
    snapshot_id = f"ev-{uuid.uuid4().hex[:12]}"
    summary = document.summary()
    with get_session() as session:
        _engagement_or_404(session, engagement_id)
        row = EvidenceSnapshotRow(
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
            action="evidence.uploaded",
            artefact_type="evidence_snapshot",
            artefact_id=snapshot_id,
            engagement_id=engagement_id,
            detail={
                "streamType": stream_type,
                "sourceSystem": document.source_system,
                "sourceName": document.source_name,
                "extractId": document.extract_id,
                "contractVersion": document.contract_version,
                "redaction": document.redaction,
                **summary,
            },
        )
        session.commit()
        session.refresh(row)
        return _to_snapshot(row)


def _refused(exc: EvidenceFileError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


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
            payload.csv, source_name=payload.filename, extracted_by=actor.id
        )
    except EvidenceFileError as exc:
        raise _refused(exc) from exc
    return _store(
        document,
        engagement_id=engagement_id,
        stream_type=payload.stream_type,
        actor=actor,
    )


@router.post("/{engagement_id}/xes", response_model=SnapshotModel)
def upload_xes(
    engagement_id: str,
    payload: XesUploadRequest,
    actor: Actor = ActorDep,
) -> SnapshotModel:
    """Store one XES log. It fills the same section as the CSV event log."""
    require_consultant(actor, "Only consultants may upload evidence")
    validate_stream_or_custom(payload.stream_type)
    try:
        document = parse_xes(
            payload.xes, source_name=payload.filename, extracted_by=actor.id
        )
    except EvidenceFileError as exc:
        raise _refused(exc) from exc
    return _store(
        document,
        engagement_id=engagement_id,
        stream_type=payload.stream_type,
        actor=actor,
    )


@router.post("/{engagement_id}/kpi", response_model=SnapshotModel)
def upload_kpi(
    engagement_id: str,
    payload: KpiUploadRequest,
    actor: Actor = ActorDep,
) -> SnapshotModel:
    """Store one KPI export. Nothing here matches a metric to a goal."""
    require_consultant(actor, "Only consultants may upload evidence")
    validate_stream_or_custom(payload.stream_type)
    try:
        document = parse_kpi_export(
            payload.csv, source_name=payload.filename, extracted_by=actor.id
        )
    except EvidenceFileError as exc:
        raise _refused(exc) from exc
    return _store(
        document,
        engagement_id=engagement_id,
        stream_type=payload.stream_type,
        actor=actor,
    )


@router.post("/{engagement_id}/schema", response_model=SnapshotModel)
def upload_schema(
    engagement_id: str,
    payload: SchemaUploadRequest,
    actor: Actor = ActorDep,
) -> SnapshotModel:
    """Store one data-dictionary export. A stream is optional here."""
    require_consultant(actor, "Only consultants may upload evidence")
    if payload.stream_type:
        validate_stream_or_custom(payload.stream_type)
    try:
        document = parse_schema_export(
            payload.csv, source_name=payload.filename, extracted_by=actor.id
        )
    except EvidenceFileError as exc:
        raise _refused(exc) from exc
    return _store(
        document,
        engagement_id=engagement_id,
        stream_type=payload.stream_type,
        actor=actor,
    )


@router.post("/{engagement_id}/samples", response_model=SnapshotModel)
def upload_samples(
    engagement_id: str,
    payload: SamplesUploadRequest,
    actor: Actor = ActorDep,
) -> SnapshotModel:
    """Store redacted record samples.

    The server inspects nothing: `redactionDeclared` must be true, and the
    snapshot records that a declaration was made and by whom.
    """
    require_consultant(actor, "Only consultants may upload evidence")
    if payload.stream_type:
        validate_stream_or_custom(payload.stream_type)
    try:
        document = parse_record_samples(
            payload.csv,
            source_name=payload.filename,
            extracted_by=actor.id,
            redaction_declared=payload.redaction_declared,
        )
    except EvidenceFileError as exc:
        raise _refused(exc) from exc
    return _store(
        document,
        engagement_id=engagement_id,
        stream_type=payload.stream_type,
        actor=actor,
    )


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


@router.get("/{engagement_id}/{snapshot_id}", response_model=SnapshotDocumentModel)
def read_snapshot(
    engagement_id: str, snapshot_id: str, actor: Actor = ActorDep
) -> SnapshotDocumentModel:
    """One snapshot with the sections it carries, as it was stored."""
    del actor  # membership gate only; any participant may read
    with get_session() as session:
        _engagement_or_404(session, engagement_id)
        snapshot = _snapshot_or_404(session, engagement_id, snapshot_id)

        events = [
            EvidenceEvent(
                case_key=row.case_key,
                activity=row.activity,
                occurred_at=row.occurred_at,
                ordinal=row.ordinal,
            )
            for row in session.exec(
                select(EvidenceEventRow)
                .where(EvidenceEventRow.snapshot_id == snapshot_id)
                .order_by(EvidenceEventRow.id)
            ).all()
        ]
        metrics = [
            EvidenceMetric(
                name=row.name,
                value=row.value,
                unit=row.unit,
                period_start=row.period_start,
                period_end=row.period_end,
            )
            for row in session.exec(
                select(EvidenceMetricRow)
                .where(EvidenceMetricRow.snapshot_id == snapshot_id)
                .order_by(EvidenceMetricRow.id)
            ).all()
        ]
        schema_fields = [
            EvidenceSchemaField(
                object_name=row.object_name,
                field_name=row.field_name,
                data_type=row.data_type,
                nullable=row.nullable,
                relates_to=row.relates_to,
            )
            for row in session.exec(
                select(EvidenceSchemaFieldRow)
                .where(EvidenceSchemaFieldRow.snapshot_id == snapshot_id)
                .order_by(EvidenceSchemaFieldRow.id)
            ).all()
        ]
        samples = [
            EvidenceSample(
                object_name=row.object_name,
                ordinal=row.ordinal,
                values=dict(row.values or {}),
            )
            for row in session.exec(
                select(EvidenceSampleRow)
                .where(EvidenceSampleRow.snapshot_id == snapshot_id)
                .order_by(EvidenceSampleRow.id)
            ).all()
        ]

        return SnapshotDocumentModel(
            **_to_snapshot(snapshot).model_dump(by_alias=False),
            events=events,
            metrics=metrics,
            schema_fields=schema_fields,
            samples=samples,
        )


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
        snapshot = _snapshot_or_404(session, engagement_id, snapshot_id)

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

        # A KPI, schema or samples snapshot has no activities. Comparing it
        # would report every step as missing in the system, which is a claim
        # about the client's process that this evidence does not make.
        if not activities:
            return FindingsResultModel(
                snapshot_id=snapshot_id,
                stream_type=snapshot.stream_type,
                compared=False,
                reason=(
                    "This snapshot carries no event log, so there is nothing to "
                    "check the process against."
                ),
                findings=[],
                summary={},
            )

        if not snapshot.stream_type:
            return FindingsResultModel(
                snapshot_id=snapshot_id,
                stream_type=None,
                compared=False,
                reason=(
                    "This snapshot is not scoped to a value stream, so there is "
                    "no process to check it against."
                ),
                findings=[],
                summary={},
            )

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

        steps = extract_tasks(state.bpmn_xml)
        stream_type = snapshot.stream_type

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
        stream_type=stream_type,
        compared=True,
        reason=None,
        findings=findings,
        summary=summary,
    )
