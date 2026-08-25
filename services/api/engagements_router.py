"""Engagement + value stream persistence (Postgres). JSON shape mirrors
apps/web/lib/types Engagement/ValueStream so the TS services can swap from
the mock store without UI changes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import select, Session

from audit import Actor, ActorDep, record_audit
from agent_schedule import upsert_schedule_row
from db import get_session, now_iso
from db_models import (
    ActorRow,
    AgentScheduleRow,
    CommentRow,
    ConnectorConnectionRow,
    ConnectorMappingRow,
    EngagementRow,
    InitiativeRow,
    MethodParamRow,
    MethodRow,
    ProcessGlobalRow,
    ProcessStateRow,
    ProcessStepRow,
    SolutionOptionRow,
    TeleologyRowDB,
    ValueStreamRow,
)
from fuseki_client import FusekiClient
from fuseki_safe import fetch_graph_or_empty
from models import AgentScheduleModel, AgentSchedulesPutRequest
from profiles import FUNCTION_UNIT_LIBRARY, load_profile
from scope import ConsultantDep, require_consultant, require_reviewer
from stream_ids import STREAM_LABELS, STREAM_TYPES, validate_stream

router = APIRouter(prefix="/api/v1/engagements", tags=["engagements"])
fuseki = FusekiClient()


class ValueStreamModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    type: str
    label: str | None = None
    enabled: bool = True
    baseline_id: str = Field(alias="baselineId")
    baseline_loaded: bool = Field(alias="baselineLoaded")
    approval_status: str = Field(alias="approvalStatus")


class ValueStreamConfigModel(BaseModel):
    type: str
    label: str
    enabled: bool = True


class UpdateEngagementConfigRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    function_units: list[str] = Field(alias="functionUnits")
    value_streams: list[ValueStreamConfigModel] = Field(alias="valueStreams")


class EngagementModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    name: str
    client: str
    status: str
    description: str | None = None
    industry: str
    participants: list[dict]
    value_streams: list[ValueStreamModel] = Field(alias="valueStreams")
    # Per-engagement config (seeded from the industry profile at create time;
    # falls back to the profile for rows that predate the feature).
    function_units: list[str] = Field(alias="functionUnits")
    value_stream_config: list[ValueStreamConfigModel] = Field(alias="valueStreamConfig")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class CreateEngagementRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    client: str
    description: str | None = None
    industry: str = "generic"


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    approval_status: str = Field(alias="approvalStatus")


def _to_model(row: EngagementRow, streams: list[ValueStreamRow]) -> EngagementModel:
    profile = load_profile(row.industry)
    function_units = row.function_units or profile["functionUnits"]
    stream_config = row.value_streams_config or profile["valueStreams"]
    config_by_type = {
        item["type"]: {
            "label": item.get("label") or STREAM_LABELS.get(item["type"], item["type"]),
            "enabled": item.get("enabled", True),
        }
        for item in stream_config
        if item.get("type")
    }
    # Order streams by engagement config insertion order first,
    # then by canonical STREAM_TYPES, then unknowns.
    config_types = [item["type"] for item in stream_config if item.get("type")]
    config_order = {t: i for i, t in enumerate(config_types)}
    canonical_order = {t: i for i, t in enumerate(STREAM_TYPES)}
    def _stream_key(s: ValueStreamRow):
        t = s.type
        if t in config_order:
            return (0, config_order[t])
        if t in canonical_order:
            return (1, canonical_order[t])
        return (2, 99)
    return EngagementModel(
        id=row.id,
        name=row.name,
        client=row.client,
        status=row.status,
        description=row.description,
        industry=row.industry,
        participants=row.participants or [],
        value_streams=[
            ValueStreamModel(
                id=s.id,
                type=s.type,
                label=config_by_type.get(s.type, {}).get(
                    "label", STREAM_LABELS.get(s.type, s.type)
                ),
                enabled=config_by_type.get(s.type, {}).get("enabled", True),
                baseline_id=s.baseline_id,
                baseline_loaded=s.baseline_loaded,
                approval_status=s.approval_status,
            )
            for s in sorted(streams, key=_stream_key)
        ],
        function_units=function_units,
        value_stream_config=[
            ValueStreamConfigModel(
                type=s["type"],
                label=s.get("label") or STREAM_LABELS.get(s["type"], s["type"]),
                enabled=s.get("enabled", True),
            )
            for s in stream_config
            if s.get("type")
        ],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _normalize_config(
    function_units: list[str], value_streams: list[ValueStreamConfigModel]
) -> tuple[list[str], list[dict[str, Any]]]:
    if not function_units:
        raise HTTPException(status_code=422, detail="functionUnits must not be empty")
    if len(function_units) != len(set(function_units)):
        raise HTTPException(status_code=422, detail="functionUnits must be unique")
    invalid_units = [unit for unit in function_units if unit not in FUNCTION_UNIT_LIBRARY]
    if invalid_units:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown functionUnits: {', '.join(invalid_units)}",
        )

    if not value_streams:
        raise HTTPException(status_code=422, detail="valueStreams must not be empty")

    normalized_streams: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    enabled_count = 0
    for item in value_streams:
        stream_type = (item.type or "").strip()
        label = (item.label or "").strip()
        if not stream_type:
            raise HTTPException(status_code=422, detail="valueStreams.type must not be empty")
        if not label:
            raise HTTPException(status_code=422, detail="valueStreams.label must not be empty")
        if stream_type in seen_types:
            raise HTTPException(status_code=422, detail="valueStreams types must be unique")
        seen_types.add(stream_type)
        if item.enabled:
            enabled_count += 1
        normalized_streams.append(
            {"type": stream_type, "label": label, "enabled": item.enabled}
        )

    if enabled_count < 1:
        raise HTTPException(
            status_code=422, detail="valueStreams must include at least one enabled stream"
        )

    return function_units, normalized_streams


def _ensure_stream_rows(session: Session, engagement_id: str, types: list[str]) -> None:
    existing = {
        row.type
        for row in session.exec(
            select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
        ).all()
    }
    for stream_type in types:
        if stream_type in existing:
            continue
        session.add(
            ValueStreamRow(
                id=f"stream-{stream_type}-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type=stream_type,
                baseline_id=f"baseline-{stream_type}",
            )
        )


def _streams_for(session, engagement_id: str) -> list[ValueStreamRow]:
    rows = session.exec(
        select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
    ).all()
    order = {t: i for i, t in enumerate(STREAM_TYPES)}
    return sorted(rows, key=lambda s: order.get(s.type, 99))


def _get_or_404(session, engagement_id: str) -> EngagementRow:
    row = session.get(EngagementRow, engagement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Engagement not found")
    return row


def _schedule_to_model(row: AgentScheduleRow) -> AgentScheduleModel:
    return AgentScheduleModel(
        id=row.id,
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        job_type=row.job_type,
        enabled=row.enabled,
        interval_hours=row.interval_hours,
        last_run_at=row.last_run_at,
        next_due_at=row.next_due_at,
        updated_at=row.updated_at,
    )


def _schedule_rows_for(session, engagement_id: str) -> list[AgentScheduleRow]:
    return list(
        session.exec(
            select(AgentScheduleRow)
            .where(AgentScheduleRow.engagement_id == engagement_id)
            .order_by(AgentScheduleRow.stream_type, AgentScheduleRow.job_type)
        ).all()
    )


@router.get("", response_model=list[EngagementModel])
def list_engagements(actor: Actor = ActorDep) -> list[EngagementModel]:
    with get_session() as session:
        rows = session.exec(
            select(EngagementRow).order_by(EngagementRow.created_at.desc())
        ).all()
        return [_to_model(row, _streams_for(session, row.id)) for row in rows]


@router.post("", response_model=EngagementModel)
def create_engagement(
    payload: CreateEngagementRequest, actor: Actor = ActorDep
) -> EngagementModel:
    with get_session() as session:
        engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
        timestamp = now_iso()
        profile = load_profile(payload.industry)
        stream_types = [s["type"] for s in profile["valueStreams"]] or STREAM_TYPES
        row = EngagementRow(
            id=engagement_id,
            name=payload.name,
            client=payload.client,
            description=payload.description,
            industry=payload.industry,
            status="draft",
            participants=[
                {
                    "userId": "user-consultant-1",
                    "displayName": "Alex Morgan",
                    "role": "consultant",
                }
            ],
            function_units=profile["functionUnits"],
            value_streams_config=profile["valueStreams"],
            created_at=timestamp,
            updated_at=timestamp,
        )
        session.add(row)
        streams = [
            ValueStreamRow(
                id=f"stream-{stream_type}-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type=stream_type,
                baseline_id=f"baseline-{stream_type}",
            )
            for stream_type in stream_types
        ]
        for stream in streams:
            session.add(stream)
        record_audit(
            session,
            actor,
            action="engagement.created",
            artefact_type="engagement",
            artefact_id=engagement_id,
            engagement_id=engagement_id,
            detail={"name": payload.name, "client": payload.client, "industry": payload.industry},
        )
        session.commit()
        session.refresh(row)
        return _to_model(row, _streams_for(session, engagement_id))


class EngagementProgressModel(BaseModel):
    """Real per-step completion, derived from artefact state (spec §10:
    the stepper shows checkmarks on complete — not positional guesses)."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    streams: bool
    process: bool
    ontology: bool
    teleology: bool
    connectors: bool
    review: bool
    first_loaded_stream: str | None = Field(default=None, alias="firstLoadedStream")


@router.get("/{engagement_id}/progress", response_model=EngagementProgressModel)
async def get_progress(
    engagement_id: str, actor: Actor = ActorDep
) -> EngagementProgressModel:
    with get_session() as session:
        _get_or_404(session, engagement_id)
        streams = _streams_for(session, engagement_id)
        loaded = [s for s in streams if s.baseline_loaded]

        process_done = False
        for state in session.exec(
            select(ProcessStateRow).where(
                ProcessStateRow.engagement_id == engagement_id
            )
        ).all():
            meta = state.element_meta or {}
            if any(entry.get("functionUnit") for entry in meta.values()):
                process_done = True
                break

        teleology_done = any(
            row.goals or row.gaps or row.ambitions
            for row in session.exec(
                select(TeleologyRowDB).where(
                    TeleologyRowDB.engagement_id == engagement_id
                )
            ).all()
        )

        review_done = bool(loaded) and all(
            s.approval_status == "approved" for s in loaded
        )
        loaded_types = [s.type for s in loaded]

    ontology_done = False
    for stream_type in loaded_types:
            classes = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)
            if any(c["mappedConcepts"] or c["linkedBpmnElements"] for c in classes):
                ontology_done = True
                break

    return EngagementProgressModel(
        streams=bool(loaded),
        process=process_done,
        ontology=ontology_done,
        teleology=teleology_done,
        connectors=False,  # optional step — never gates the journey
        review=review_done,
        first_loaded_stream=loaded_types[0] if loaded_types else None,
    )


@router.get("/{engagement_id}", response_model=EngagementModel)
def get_engagement(engagement_id: str, actor: Actor = ActorDep) -> EngagementModel:
    with get_session() as session:
        row = _get_or_404(session, engagement_id)
        return _to_model(row, _streams_for(session, engagement_id))


@router.patch(
    "/{engagement_id}/config",
    response_model=EngagementModel,
)
def update_engagement_config(
    engagement_id: str,
    payload: UpdateEngagementConfigRequest,
    actor: Actor = ActorDep,
) -> EngagementModel:
    require_consultant(actor)
    normalized_units, normalized_streams = _normalize_config(
        payload.function_units, payload.value_streams
    )
    with get_session() as session:
        row = _get_or_404(session, engagement_id)
        row.function_units = normalized_units
        row.value_streams_config = normalized_streams
        row.updated_at = now_iso()
        _ensure_stream_rows(
            session,
            engagement_id,
            [stream["type"] for stream in normalized_streams],
        )
        session.add(row)
        record_audit(
            session,
            actor,
            action="engagement.config_updated",
            artefact_type="engagement",
            artefact_id=engagement_id,
            engagement_id=engagement_id,
            detail={
                "functionUnits": normalized_units,
                "valueStreams": normalized_streams,
            },
        )
        session.commit()
        session.refresh(row)
        return _to_model(row, _streams_for(session, engagement_id))


@router.get(
    "/{engagement_id}/agent-schedules",
    response_model=list[AgentScheduleModel],
)
def list_agent_schedules(
    engagement_id: str, actor: Actor = ActorDep
) -> list[AgentScheduleModel]:
    with get_session() as session:
        _get_or_404(session, engagement_id)
        return [_schedule_to_model(row) for row in _schedule_rows_for(session, engagement_id)]


@router.put(
    "/{engagement_id}/agent-schedules",
    response_model=list[AgentScheduleModel],
)
def put_agent_schedules(
    engagement_id: str,
    payload: AgentSchedulesPutRequest,
    actor: Actor = ConsultantDep,
) -> list[AgentScheduleModel]:
    now = datetime.now(timezone.utc)
    with get_session() as session:
        _get_or_404(session, engagement_id)
        valid_streams = {stream.type for stream in _streams_for(session, engagement_id)}
        existing = {
            (row.stream_type, row.job_type): row
            for row in _schedule_rows_for(session, engagement_id)
        }

        for item in payload.schedules:
            validate_stream(item.stream_type)
            if item.stream_type not in valid_streams:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stream not configured for engagement: {item.stream_type}",
                )
            row = upsert_schedule_row(
                existing.get((item.stream_type, item.job_type)),
                engagement_id=engagement_id,
                stream_type=item.stream_type,
                job_type=item.job_type,
                enabled=item.enabled,
                interval_hours=item.interval_hours,
                now=now,
            )
            session.add(row)

        record_audit(
            session,
            actor,
            action="engagement.agent_schedules_updated",
            artefact_type="engagement",
            artefact_id=engagement_id,
            engagement_id=engagement_id,
            detail={"count": len(payload.schedules)},
        )
        session.commit()
        return [_schedule_to_model(row) for row in _schedule_rows_for(session, engagement_id)]


@router.post(
    "/{engagement_id}/streams/{stream_type}/load-baseline",
    response_model=EngagementModel,
)
def load_baseline(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> EngagementModel:
    with get_session() as session:
        row = _get_or_404(session, engagement_id)
        stream = session.exec(
            select(ValueStreamRow).where(
                ValueStreamRow.engagement_id == engagement_id,
                ValueStreamRow.type == stream_type,
            )
        ).first()
        if not stream:
            raise HTTPException(status_code=404, detail="Stream not found")
        stream.baseline_loaded = True
        row.updated_at = now_iso()
        session.add(stream)
        session.add(row)
        record_audit(
            session,
            actor,
            action="stream.baseline_loaded",
            artefact_type="value_stream",
            artefact_id=stream.id,
            engagement_id=engagement_id,
            detail={"streamType": stream_type, "baselineId": stream.baseline_id},
        )
        session.commit()
        return _to_model(row, _streams_for(session, engagement_id))


@router.patch(
    "/{engagement_id}/streams/{stream_type}/approval",
    response_model=EngagementModel,
)
def set_stream_approval(
    engagement_id: str,
    stream_type: str,
    payload: ApprovalRequest,
    actor: Actor = ActorDep,
) -> EngagementModel:
    require_reviewer(actor)
    with get_session() as session:
        row = _get_or_404(session, engagement_id)
        stream = session.exec(
            select(ValueStreamRow).where(
                ValueStreamRow.engagement_id == engagement_id,
                ValueStreamRow.type == stream_type,
            )
        ).first()
        if not stream:
            raise HTTPException(status_code=404, detail="Stream not found")
        previous = stream.approval_status
        stream.approval_status = payload.approval_status
        row.updated_at = now_iso()
        session.add(stream)
        session.add(row)
        record_audit(
            session,
            actor,
            action="stream.approval_changed",
            artefact_type="value_stream",
            artefact_id=stream.id,
            engagement_id=engagement_id,
            detail={
                "streamType": stream_type,
                "from": previous,
                "to": payload.approval_status,
            },
        )
        session.commit()
        return _to_model(row, _streams_for(session, engagement_id))


@router.delete("/{engagement_id}", status_code=204)
async def delete_engagement(
    engagement_id: str, actor: Actor = ConsultantDep
) -> None:
    """Delete engagement and all child rows (FK-first). Audit events are kept;
    engagement.deleted is recorded before removal. Fuseki graphs cleared best-effort."""
    with get_session() as session:
        row = _get_or_404(session, engagement_id)

        record_audit(
            session,
            actor,
            action="engagement.deleted",
            artefact_type="engagement",
            artefact_id=engagement_id,
            engagement_id=engagement_id,
            detail={"name": row.name, "client": row.client},
        )

        for comment in session.exec(
            select(CommentRow).where(CommentRow.engagement_id == engagement_id)
        ).all():
            session.delete(comment)
        for teleology in session.exec(
            select(TeleologyRowDB).where(
                TeleologyRowDB.engagement_id == engagement_id
            )
        ).all():
            session.delete(teleology)
        for process in session.exec(
            select(ProcessStateRow).where(
                ProcessStateRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(process)
        for mapping in session.exec(
            select(ConnectorMappingRow).where(
                ConnectorMappingRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(mapping)
        for connection in session.exec(
            select(ConnectorConnectionRow).where(
                ConnectorConnectionRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(connection)
        for option in session.exec(
            select(SolutionOptionRow).where(
                SolutionOptionRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(option)
        for initiative in session.exec(
            select(InitiativeRow).where(
                InitiativeRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(initiative)
        for stream in session.exec(
            select(ValueStreamRow).where(
                ValueStreamRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(stream)

        # Actor–method process model (steps + globals, then engagement-scoped
        # methods/params/actors; catalog rows have NULL engagement_id and stay).
        for step in session.exec(
            select(ProcessStepRow).where(
                ProcessStepRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(step)
        for glob in session.exec(
            select(ProcessGlobalRow).where(
                ProcessGlobalRow.engagement_id == engagement_id
            )
        ).all():
            session.delete(glob)
        eng_methods = session.exec(
            select(MethodRow).where(MethodRow.engagement_id == engagement_id)
        ).all()
        for method in eng_methods:
            for param in session.exec(
                select(MethodParamRow).where(
                    MethodParamRow.method_id == method.id
                )
            ).all():
                session.delete(param)
            session.delete(method)
        for actor in session.exec(
            select(ActorRow).where(ActorRow.engagement_id == engagement_id)
        ).all():
            session.delete(actor)

        session.flush()
        session.delete(row)
        session.commit()

    for stream_type in STREAM_TYPES:
        try:
            await fuseki.clear_graph(fuseki.graph_uri(engagement_id, stream_type))
        except Exception:
            pass
