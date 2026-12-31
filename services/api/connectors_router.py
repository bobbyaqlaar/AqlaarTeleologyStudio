"""Real Salesforce/Jira connectors (spec §15 'real connector APIs').

State (connections + field mappings) is Postgres-backed. Connect validates
credentials against the live system; preview pulls live sample values for
the engagement's mapped source fields; apply writes ready values into the
stream's process state (element_meta[<element>]["connectorData"]) so the
Process/Ontology workspaces can surface them for consultant validation.

JSON mirrors apps/web/lib/types connector shapes so the web service swaps
from the mock store without UI changes. When server credentials are absent
the connect endpoint returns 503 with a hint; the web keeps its mock
fallback for API-down/unconfigured dev.
"""

from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from membership import gate_engagement_access
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

import connector_clients
import evidence_jira
import evidence_salesforce
import evidence_store
from audit import Actor, ActorDep, record_audit
from bpmn_utils import extract_tasks
from process_router import locked_state
from process_targets import apply_message, bpmn_step_status
from db import get_session, now_iso
from db_models import (
    ConnectorConnectionRow,
    ConnectorMappingRow,
    EngagementRow,
    ProcessStateRow,
)
from scope import require_consultant

router = APIRouter(
    prefix="/api/v1/connectors",
    tags=["connectors"],
    dependencies=[Depends(gate_engagement_access)],
)

CONNECTOR_TYPES = ("salesforce", "jira")

DEFAULT_INSTANCE_URLS = {
    "salesforce": "https://acme.my.salesforce.com",
    "jira": "https://acme.atlassian.net",
}

# Mirror of apps/web/lib/mock/fixtures/connector-fixtures.ts defaultMappings
DEFAULT_MAPPINGS: list[dict] = [
    {
        "connector_type": "salesforce",
        "source_field": "Opportunity.StageName",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "o2c",
    },
    {
        "connector_type": "salesforce",
        "source_field": "Account.CreditScore",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "o2c",
    },
    {
        "connector_type": "salesforce",
        "source_field": "Order.FulfillmentStatus",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "o2c",
    },
    {
        "connector_type": "salesforce",
        "source_field": "Invoice.Status",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "o2c",
    },
    {
        "connector_type": "salesforce",
        "source_field": "Payment.AmountReceived",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "o2c",
    },
    {
        "connector_type": "salesforce",
        "source_field": "Product2.Name",
        "target_field": "ots:ProductConcept",
        "target_type": "owl_class",
        "target_label": "Product concept",
        "stream_type": "c2m",
    },
    {
        "connector_type": "jira",
        "source_field": "IssueType.name",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "t2r",
    },
    {
        "connector_type": "jira",
        "source_field": "Priority.name",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "t2r",
    },
    {
        "connector_type": "jira",
        "source_field": "Status.name",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "t2r",
    },
    {
        "connector_type": "jira",
        "source_field": "Resolution.name",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "t2r",
    },
    {
        "connector_type": "jira",
        "source_field": "CustomField.slaBreached",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "t2r",
    },
    {
        "connector_type": "jira",
        "source_field": "IssueType.name",
        "target_field": "",
        "target_type": "bpmn_task",
        "target_label": "",
        "stream_type": "h2r",
    },
]


class ConnectionModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    connector_type: str = Field(alias="connectorType")
    connected: bool
    instance_url: str = Field(alias="instanceUrl")
    last_sync_at: str | None = Field(default=None, alias="lastSyncAt")
    last_preview_at: str | None = Field(default=None, alias="lastPreviewAt")
    last_applied_at: str | None = Field(default=None, alias="lastAppliedAt")
    configured: bool  # server-side credentials present for this connector


class MappingModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    connector_type: str = Field(alias="connectorType")
    source_field: str = Field(alias="sourceField")
    target_field: str = Field(alias="targetField")
    target_type: str = Field(alias="targetType")
    target_label: str = Field(alias="targetLabel")
    stream_type: str = Field(alias="streamType")


class ConnectRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    instance_url: str = Field(alias="instanceUrl")


class UpdateMappingRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source_field: str | None = Field(default=None, alias="sourceField")
    target_field: str | None = Field(default=None, alias="targetField")
    target_label: str | None = Field(default=None, alias="targetLabel")
    target_type: str | None = Field(default=None, alias="targetType")


class PreviewRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    stream_type: str = Field(alias="streamType")


class PreviewItemModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    source_field: str = Field(alias="sourceField")
    source_value: str = Field(alias="sourceValue")
    target_field: str = Field(alias="targetField")
    target_label: str = Field(alias="targetLabel")
    target_type: str = Field(alias="targetType")
    stream_type: str = Field(alias="streamType")
    status: str  # ready | conflict | unmapped
    note: str | None = None


class PreviewSummaryModel(BaseModel):
    ready: int
    conflict: int
    unmapped: int


class PreviewResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    connector_type: str = Field(alias="connectorType")
    stream_type: str = Field(alias="streamType")
    #: The extract this preview was matched against. Apply quotes it back so
    #: the import writes the evidence the consultant looked at.
    snapshot_id: str | None = Field(default=None, alias="snapshotId")
    items: list[PreviewItemModel]
    summary: PreviewSummaryModel
    error: str | None = None


class ApplyRequest(BaseModel):
    """What apply is allowed to be told: which stream and which extract.

    There is no `preview` field. A client-posted item is not evidence that the
    server agreed to write it, so apply reads the named snapshot's own rows.
    An older build still posts `preview`; the model ignores unknown keys, so
    that request keeps working and the payload is never read.

    `snapshotId` is an identifier, not content: it chooses which stored
    extract to import, and every value written still comes from that
    extract's rows. Omitting it takes the newest extract for this connector
    and stream.
    """

    model_config = ConfigDict(populate_by_name=True)

    stream_type: str = Field(alias="streamType")
    snapshot_id: str | None = Field(default=None, alias="snapshotId")


class ApplyResultModel(BaseModel):
    applied: int
    skipped: int
    message: str


def _has_state(session, engagement_id: str) -> bool:
    """True when this engagement already has its connector rows."""
    return (
        session.exec(
            select(ConnectorConnectionRow).where(
                ConnectorConnectionRow.engagement_id == engagement_id
            )
        ).first()
        is not None
    )


def _ensure_state(session, engagement_id: str) -> None:
    """Seed this engagement's connector rows once, whoever gets there first.

    The connectors page opens two GETs at once and both land here, so on a
    first visit both read no rows and both insert. The connection row is keyed
    on (engagement, type), so the loser's commit raises. That is a race, not a
    failure: the rows it wanted exist, so it reads them and carries on.
    """
    if not session.get(EngagementRow, engagement_id):
        raise HTTPException(status_code=404, detail="Engagement not found")
    if _has_state(session, engagement_id):
        return
    for connector_type in CONNECTOR_TYPES:
        session.add(
            ConnectorConnectionRow(
                engagement_id=engagement_id,
                connector_type=connector_type,
                instance_url=DEFAULT_INSTANCE_URLS[connector_type],
            )
        )
    for mapping in DEFAULT_MAPPINGS:
        session.add(
            ConnectorMappingRow(
                id=f"map-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                **mapping,
            )
        )
    try:
        session.commit()
    except IntegrityError:
        # Another request seeded between the read above and this commit. The
        # whole seed is one transaction, so nothing of this one's is left
        # behind. Only re-raise when the rows are genuinely not there, so a
        # real constraint failure is not reported as a seeded workspace.
        session.rollback()
        if not _has_state(session, engagement_id):
            raise


def _connection_or_404(
    session, engagement_id: str, connector_type: str
) -> ConnectorConnectionRow:
    if connector_type not in CONNECTOR_TYPES:
        raise HTTPException(status_code=400, detail="Unknown connector type")
    row = session.get(ConnectorConnectionRow, (engagement_id, connector_type))
    if not row:
        raise HTTPException(status_code=404, detail="Connector not found")
    return row


def _to_connection(row: ConnectorConnectionRow) -> ConnectionModel:
    return ConnectionModel(
        engagement_id=row.engagement_id,
        connector_type=row.connector_type,
        connected=row.connected,
        instance_url=row.instance_url,
        last_sync_at=row.last_sync_at,
        last_preview_at=row.last_preview_at,
        last_applied_at=row.last_applied_at,
        configured=connector_clients.configured(row.connector_type),
    )


def _to_mapping(row: ConnectorMappingRow) -> MappingModel:
    return MappingModel(
        id=row.id,
        engagement_id=row.engagement_id,
        connector_type=row.connector_type,
        source_field=row.source_field,
        target_field=row.target_field,
        target_type=row.target_type,
        target_label=row.target_label,
        stream_type=row.stream_type,
    )


@router.get("/{engagement_id}", response_model=list[ConnectionModel])
def list_connections(
    engagement_id: str, actor: Actor = ActorDep
) -> list[ConnectionModel]:
    with get_session() as session:
        _ensure_state(session, engagement_id)
        rows = session.exec(
            select(ConnectorConnectionRow).where(
                ConnectorConnectionRow.engagement_id == engagement_id
            )
        ).all()
        return [
            _to_connection(row)
            for row in sorted(rows, key=lambda r: r.connector_type, reverse=True)
        ]


@router.get("/{engagement_id}/mappings", response_model=list[MappingModel])
def list_mappings(
    engagement_id: str,
    connector_type: str | None = Query(default=None, alias="connectorType"),
    stream_type: str | None = Query(default=None, alias="streamType"),
    actor: Actor = ActorDep,
) -> list[MappingModel]:
    with get_session() as session:
        _ensure_state(session, engagement_id)
        query = select(ConnectorMappingRow).where(
            ConnectorMappingRow.engagement_id == engagement_id
        )
        if connector_type:
            query = query.where(ConnectorMappingRow.connector_type == connector_type)
        if stream_type:
            query = query.where(ConnectorMappingRow.stream_type == stream_type)
        return [_to_mapping(row) for row in session.exec(query).all()]


@router.post(
    "/{engagement_id}/{connector_type}/connect", response_model=ConnectionModel
)
async def connect(
    engagement_id: str,
    connector_type: str,
    payload: ConnectRequest,
    actor: Actor = ActorDep,
) -> ConnectionModel:
    require_consultant(actor, "Only consultants may connect a system")
    instance_url = payload.instance_url.strip() or DEFAULT_INSTANCE_URLS.get(
        connector_type, ""
    )
    if not connector_clients.configured(connector_type):
        raise HTTPException(
            status_code=503,
            detail=connector_clients.missing_credentials_hint(connector_type),
        )
    try:
        await connector_clients.VALIDATORS[connector_type](instance_url)
    except connector_clients.ConnectorError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    def _record() -> ConnectionModel:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            _ensure_state(session, engagement_id)
            row = _connection_or_404(session, engagement_id, connector_type)
            row.connected = True
            row.instance_url = instance_url
            row.last_sync_at = now_iso()
            session.add(row)
            record_audit(
                session,
                actor,
                action="connector.connected",
                artefact_type="connector",
                artefact_id=f"{engagement_id}/{connector_type}",
                engagement_id=engagement_id,
                detail={"connectorType": connector_type, "instanceUrl": instance_url},
            )
            session.commit()
            session.refresh(row)
            return _to_connection(row)

    return await asyncio.to_thread(_record)


@router.post(
    "/{engagement_id}/{connector_type}/disconnect", response_model=ConnectionModel
)
def disconnect(
    engagement_id: str, connector_type: str, actor: Actor = ActorDep
) -> ConnectionModel:
    require_consultant(actor, "Only consultants may disconnect a system")
    with get_session() as session:
        _ensure_state(session, engagement_id)
        row = _connection_or_404(session, engagement_id, connector_type)
        row.connected = False
        row.last_sync_at = None
        row.last_preview_at = None
        session.add(row)
        record_audit(
            session,
            actor,
            action="connector.disconnected",
            artefact_type="connector",
            artefact_id=f"{engagement_id}/{connector_type}",
            engagement_id=engagement_id,
            detail={"connectorType": connector_type},
        )
        session.commit()
        session.refresh(row)
        return _to_connection(row)


@router.patch("/{engagement_id}/mappings/{mapping_id}", response_model=MappingModel)
def update_mapping(
    engagement_id: str,
    mapping_id: str,
    payload: UpdateMappingRequest,
    actor: Actor = ActorDep,
) -> MappingModel:
    require_consultant(actor, "Only consultants may edit connector mappings")
    with get_session() as session:
        row = session.get(ConnectorMappingRow, mapping_id)
        if not row or row.engagement_id != engagement_id:
            raise HTTPException(status_code=404, detail="Mapping not found")
        if payload.source_field is not None:
            row.source_field = payload.source_field
        if payload.target_field is not None:
            row.target_field = payload.target_field
        if payload.target_label is not None:
            row.target_label = payload.target_label
        if payload.target_type is not None:
            row.target_type = payload.target_type
        session.add(row)
        record_audit(
            session,
            actor,
            action="connector.mapping_updated",
            artefact_type="connector_mapping",
            artefact_id=mapping_id,
            engagement_id=engagement_id,
            detail={
                "connectorType": row.connector_type,
                "fields": sorted(payload.model_dump(exclude_unset=True).keys()),
            },
        )
        session.commit()
        session.refresh(row)
        return _to_mapping(row)


def _stream_tasks(session, engagement_id: str, stream_type: str) -> list[dict]:
    state = session.get(ProcessStateRow, (engagement_id, stream_type))
    return extract_tasks(state.bpmn_xml) if state else []


#: Which adapter reads which system, and how each reads its own mapping
#: strings. Replaces the SAMPLERS table that read a system without storing
#: anything.
EXTRACTORS = {
    "salesforce": evidence_salesforce.extract_salesforce,
    "jira": evidence_jira.extract_jira,
}
MAPPING_RESOLVERS = {
    "salesforce": evidence_salesforce.resolve_mapping,
    "jira": evidence_jira.resolve_mapping,
}
SOURCE_SYSTEMS = {
    "salesforce": evidence_salesforce.SOURCE_SYSTEM,
    "jira": evidence_jira.SOURCE_SYSTEM,
}


def _blank_preview(
    connector_type: str, stream_type: str, error: str
) -> PreviewResultModel:
    return PreviewResultModel(
        connector_type=connector_type,
        stream_type=stream_type,
        items=[],
        summary=PreviewSummaryModel(ready=0, conflict=0, unmapped=0),
        error=error,
    )


def _match_snapshot(
    session,
    *,
    engagement_id: str,
    connector_type: str,
    stream_type: str,
    snapshot_id: str,
) -> PreviewResultModel:
    """Match this engagement's mappings against one stored snapshot.

    Reads evidence and artefacts; calls no system. Both preview and apply go
    through here, so a write can never be wider than the preview of the same
    snapshot, and apply writes the values the consultant actually saw.
    """
    mappings = session.exec(
        select(ConnectorMappingRow).where(
            ConnectorMappingRow.engagement_id == engagement_id,
            ConnectorMappingRow.connector_type == connector_type,
            ConnectorMappingRow.stream_type == stream_type,
        )
    ).all()
    task_ids = {t["id"] for t in _stream_tasks(session, engagement_id, stream_type)}
    schema = evidence_store.schema_index(session, snapshot_id)
    resolve = MAPPING_RESOLVERS[connector_type]

    items: list[PreviewItemModel] = []
    for mapping in mappings:
        status, note = "ready", None
        value: str | None = None

        key = resolve(mapping.source_field)
        field = schema.get(key) if key else None
        if field is not None:
            value = field.example_value

        step_status = (
            bpmn_step_status(mapping.target_field, task_ids)
            if mapping.target_type == "bpmn_task"
            else None
        )
        if step_status == "conflict":
            status = "conflict"
            note = "Target BPMN element not found in this stream's process map."
        elif step_status == "unmapped":
            status = "unmapped"
            note = "No process step is mapped."
        elif key is None:
            status = "unmapped"
            note = "Source field is not written as a field of an object."
        elif field is None:
            # Discovery ran and this field was not in it. That is a different
            # fact from "the field is there and this extract saw no value".
            status = "unmapped"
            note = "Field is not in the system's schema."
        elif value is None:
            status = "unmapped"
            note = "Field is in the schema, and this extract carried no value."

        items.append(
            PreviewItemModel(
                id=f"preview-{mapping.id}",
                source_field=mapping.source_field,
                source_value=(
                    value if value is not None else f"— ({mapping.source_field})"
                ),
                target_field=mapping.target_field,
                target_label=mapping.target_label,
                target_type=mapping.target_type,
                stream_type=mapping.stream_type,
                status=status,
                note=note,
            )
        )

    return PreviewResultModel(
        connector_type=connector_type,
        stream_type=stream_type,
        snapshot_id=snapshot_id,
        items=items,
        summary=PreviewSummaryModel(
            ready=sum(1 for i in items if i.status == "ready"),
            conflict=sum(1 for i in items if i.status == "conflict"),
            unmapped=sum(1 for i in items if i.status == "unmapped"),
        ),
    )


@router.post(
    "/{engagement_id}/{connector_type}/preview", response_model=PreviewResultModel
)
async def preview(
    engagement_id: str,
    connector_type: str,
    payload: PreviewRequest,
    actor: Actor = ActorDep,
) -> PreviewResultModel:
    """Extract evidence from the system, store it, and match this stream.

    One live call. The stored snapshot is what apply then writes from, so an
    import no longer reads the system twice and no longer risks writing a
    value that changed since the consultant looked at it.
    """
    require_consultant(actor, "Only consultants may run connector preview")
    stream_type = payload.stream_type

    def _connection() -> tuple[bool, str]:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            _ensure_state(session, engagement_id)
            connection = _connection_or_404(session, engagement_id, connector_type)
            return connection.connected, connection.instance_url

    connected, instance_url = await asyncio.to_thread(_connection)
    if not connected:
        return _blank_preview(
            connector_type, stream_type, "Connect to the system before importing."
        )

    try:
        document = await EXTRACTORS[connector_type](instance_url, extracted_by=actor.id)
    except connector_clients.ConnectorError as exc:
        # Nothing was stored, so there is nothing half-read to match against.
        return _blank_preview(
            connector_type,
            stream_type,
            f"Connector error — no merge performed. {exc}",
        )

    def _store_and_match() -> PreviewResultModel:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            snapshot_id = evidence_store.store_document(
                session,
                document,
                engagement_id=engagement_id,
                stream_type=stream_type,
                actor=actor,
            )
            result = _match_snapshot(
                session,
                engagement_id=engagement_id,
                connector_type=connector_type,
                stream_type=stream_type,
                snapshot_id=snapshot_id,
            )
            row = _connection_or_404(session, engagement_id, connector_type)
            row.last_preview_at = now_iso()
            session.add(row)
            record_audit(
                session,
                actor,
                action="connector.previewed",
                artefact_type="connector",
                artefact_id=f"{engagement_id}/{connector_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "snapshotId": snapshot_id,
                    **result.summary.model_dump(),
                },
            )
            session.commit()
            return result

    result = await asyncio.to_thread(_store_and_match)

    return result


@router.post("/{engagement_id}/{connector_type}/apply", response_model=ApplyResultModel)
def apply_preview(
    engagement_id: str,
    connector_type: str,
    payload: ApplyRequest,
    actor: Actor = ActorDep,
) -> ApplyResultModel:
    """Write from a stored snapshot. No system is called.

    The request names a snapshot; the values come from that snapshot's rows,
    never from the request. That is D-16's "decisions reference server-held
    evidence by id" in the shape this product has today.
    """
    require_consultant(actor, "Only consultants may import connector data")

    with get_session() as session:
        _ensure_state(session, engagement_id)
        # Apply reads stored evidence and calls no system, but a disconnected
        # connector still means "stop importing from this system", so the
        # refusal PB-084 added stays.
        connection = _connection_or_404(session, engagement_id, connector_type)
        if not connection.connected:
            return ApplyResultModel(
                applied=0,
                skipped=0,
                message=(
                    "Import blocked — no merge performed. Connect to the system "
                    "before importing."
                ),
            )
        if payload.snapshot_id:
            snapshot = evidence_store.snapshot_in_engagement(
                session, engagement_id, payload.snapshot_id
            )
            if snapshot is None or snapshot.source_system != SOURCE_SYSTEMS.get(
                connector_type
            ):
                raise HTTPException(
                    status_code=404,
                    detail="Evidence snapshot not found for this connector",
                )
        else:
            # An older client posts no id. Fall back to the newest extract for
            # this connector and stream rather than calling the system.
            snapshot = evidence_store.latest_snapshot(
                session,
                engagement_id,
                source_system=SOURCE_SYSTEMS[connector_type],
                stream_type=payload.stream_type,
            )
            if snapshot is None:
                return ApplyResultModel(
                    applied=0,
                    skipped=0,
                    message=(
                        "Import blocked — no merge performed. Run preview first so "
                        "there is an extract to import."
                    ),
                )

        preview_result = _match_snapshot(
            session,
            engagement_id=engagement_id,
            connector_type=connector_type,
            stream_type=payload.stream_type,
            snapshot_id=snapshot.id,
        )

    ready = [item for item in preview_result.items if item.status == "ready"]
    skipped = len(preview_result.items) - len(ready)

    with get_session() as session:
        connection = _connection_or_404(session, engagement_id, connector_type)
        state = locked_state(session, engagement_id, payload.stream_type)
        applied = 0
        if not state:
            skipped += len(ready)
        else:
            task_ids = {t["id"] for t in extract_tasks(state.bpmn_xml)}
            meta = dict(state.element_meta or {})
            for item in ready:
                if item.target_type == "bpmn_task":
                    element_id = (
                        item.target_field
                        if bpmn_step_status(item.target_field, task_ids) == "ready"
                        else None
                    )
                else:
                    element_id = item.target_field or None
                if not element_id:
                    skipped += 1
                    continue
                entry = dict(meta.get(element_id, {}))
                connector_data = dict(entry.get("connectorData", {}))
                connector_data[item.source_field] = item.source_value
                entry["connectorData"] = connector_data
                meta[element_id] = entry
                applied += 1
            if applied > 0:
                state.element_meta = meta
                state.updated_at = now_iso()
                session.add(state)
                connection.last_applied_at = now_iso()
        session.add(connection)
        record_audit(
            session,
            actor,
            action="connector.applied",
            artefact_type="connector",
            artefact_id=f"{engagement_id}/{connector_type}",
            engagement_id=engagement_id,
            detail={
                "streamType": payload.stream_type,
                "applied": applied,
                "skipped": skipped,
            },
        )
        session.commit()

    return ApplyResultModel(
        applied=applied,
        skipped=skipped,
        message=apply_message(applied, payload.stream_type),
    )
