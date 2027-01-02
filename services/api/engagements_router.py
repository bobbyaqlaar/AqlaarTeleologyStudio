"""Engagement + value stream persistence (Postgres). JSON shape mirrors
apps/web/lib/types Engagement/ValueStream so the TS services can swap from
the mock store without UI changes."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
import re
from typing import Annotated, Any, Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlmodel import Session, col, func, or_, select

from audit import Actor, ActorDep, record_audit
from agent_schedule import upsert_schedule_row
from db import get_session, now_iso
from db_models import (
    ActorRow,
    AgentScheduleRow,
    ApplicationRow,
    AuditEventRow,
    CommentRow,
    ConnectorConnectionRow,
    ConnectorMappingRow,
    EngagementRow,
    InitiativeRow,
    MethodParamRow,
    MethodRow,
    PersonRow,
    PlatformRow,
    ProcessGlobalRow,
    ProcessStateRow,
    ProcessStepRow,
    SolutionOptionRow,
    TeleologyRowDB,
    ValueStreamRow,
)
from engagement_pack_store import (
    ClonedPack,
    ClonedPackContent,
    PackRefused,
    clone_pack,
    cloned_pack,
    cloned_packs,
    remove_pack,
)
from fuseki_client import (
    FusekiClient,
    engagement_graph_prefix,
    is_engagement_graph,
)
from fuseki_safe import fetch_graph_or_empty
from membership import (
    actor_from_request,
    engagement_role,
    gate_engagement_access,
    participant_record,
    record_function_units,
    record_sign_in,
)
from models import AgentScheduleModel, AgentSchedulesPutRequest
from profiles import FUNCTION_UNIT_LIBRARY, list_profiles, load_profile
from scope import ConsultantDep, require_consultant, require_reviewer
from stream_scope import all_streams_covered, loaded_in_scope
from stream_ids import (
    STREAM_LABELS,
    STREAM_TYPES,
    is_custom_stream_type,
    validate_stream,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/engagements",
    tags=["engagements"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()

ProcessOrigin = Literal["native", "copied", "custom"]

CUSTOM_FUNCTION_RE = re.compile(r"^custom-[a-z0-9][a-z0-9-]{1,47}$")

# Canonical defaults for the 11 standard function units (tokens match apps/web globals.css).
FUNCTION_UNIT_DEFAULTS: dict[str, dict[str, str]] = {
    "sales": {"label": "Sales", "token": "fn-sales"},
    "marketing": {"label": "Marketing", "token": "fn-marketing"},
    "customer_care": {"label": "Customer care", "token": "fn-customer-care"},
    "finance": {"label": "Finance", "token": "fn-finance"},
    "procurement_scm": {"label": "Procurement / SCM", "token": "fn-procurement"},
    "production": {"label": "Production", "token": "fn-production"},
    "operations": {"label": "Operations", "token": "fn-operations"},
    "hr": {"label": "Human Resources", "token": "fn-hr"},
    "products": {"label": "Products", "token": "fn-products"},
    "it": {"label": "IT", "token": "fn-it"},
    "networks": {"label": "Networks", "token": "fn-networks"},
}

VALID_FUNCTION_TOKENS: frozenset[str] = frozenset(
    item["token"] for item in FUNCTION_UNIT_DEFAULTS.values()
)


class EnterpriseFunctionInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    label: str
    standard_id: str | None = Field(default=None, alias="standardId")
    is_custom: bool = Field(default=False, alias="isCustom")
    token: str = "fn-operations"


class EnterpriseFunctionModel(EnterpriseFunctionInput):
    usage_count: int = Field(default=0, alias="usageCount")


class ValueStreamModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    type: str
    label: str | None = None
    enabled: bool = True
    origin: ProcessOrigin = "native"
    source_industry: str | None = Field(default=None, alias="sourceIndustry")
    baseline_id: str = Field(alias="baselineId")
    baseline_loaded: bool = Field(alias="baselineLoaded")
    approval_status: str = Field(alias="approvalStatus")


class ValueStreamConfigModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    type: str
    label: str
    enabled: bool = True
    origin: ProcessOrigin = "native"
    source_industry: str | None = Field(default=None, alias="sourceIndustry")


class UpdateEngagementConfigRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    industry: str | None = None
    function_units: list[str] = Field(default_factory=list, alias="functionUnits")
    enterprise_functions: list[EnterpriseFunctionInput] | None = Field(
        default=None, alias="enterpriseFunctions"
    )
    value_streams: list[ValueStreamConfigModel] = Field(alias="valueStreams")
    auto_load_templates: bool = Field(default=False, alias="autoLoadTemplates")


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
    enterprise_functions: list[EnterpriseFunctionModel] = Field(
        default_factory=list, alias="enterpriseFunctions"
    )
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


def _available_industries() -> set[str]:
    return set(list_profiles().keys()) | set(fuseki.list_baselines().keys())


def _default_enterprise_functions(unit_ids: list[str]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for unit_id in unit_ids:
        defaults = FUNCTION_UNIT_DEFAULTS.get(unit_id)
        if defaults:
            result.append(
                {
                    "id": unit_id,
                    "label": defaults["label"],
                    "standardId": unit_id,
                    "isCustom": False,
                    "token": defaults["token"],
                }
            )
    return result


def _compute_function_usage(
    session: Session, engagement_id: str, row: EngagementRow
) -> dict[str, int]:
    counts: dict[str, int] = {}

    def _bump(unit_id: str | None) -> None:
        if unit_id:
            counts[unit_id] = counts.get(unit_id, 0) + 1

    for state in session.exec(
        select(ProcessStateRow).where(ProcessStateRow.engagement_id == engagement_id)
    ).all():
        for entry in (state.element_meta or {}).values():
            if isinstance(entry, dict):
                _bump(entry.get("functionUnit"))

    for teleology in session.exec(
        select(TeleologyRowDB).where(TeleologyRowDB.engagement_id == engagement_id)
    ).all():
        _bump(teleology.function_unit)

    for actor_row in session.exec(
        select(ActorRow).where(ActorRow.engagement_id == engagement_id)
    ).all():
        _bump(actor_row.function_unit)

    for kind in (ApplicationRow, PlatformRow):
        for owner in session.exec(
            select(kind.owner_function).where(kind.engagement_id == engagement_id)
        ).all():
            _bump(owner)

    for participant in row.participants or []:
        if isinstance(participant, dict):
            for unit_id in participant.get("functionUnits") or []:
                _bump(unit_id)

    return counts


def _resolve_enterprise_functions(
    row: EngagementRow,
    profile: dict[str, Any],
    usage: dict[str, int],
) -> list[EnterpriseFunctionModel]:
    raw_entries = row.enterprise_functions or []
    if not raw_entries:
        unit_ids = row.function_units or profile["functionUnits"]
        raw_entries = _default_enterprise_functions(unit_ids)

    resolved: list[EnterpriseFunctionModel] = []
    for item in raw_entries:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        fid = str(item["id"])
        defaults = FUNCTION_UNIT_DEFAULTS.get(fid)
        is_custom = bool(item.get("isCustom", defaults is None))
        standard_id = None if is_custom else item.get("standardId", fid)
        token = item.get("token") or (
            defaults["token"] if defaults else "fn-operations"
        )
        if token not in VALID_FUNCTION_TOKENS:
            token = "fn-operations"
        label = str(item.get("label") or (defaults["label"] if defaults else fid))
        resolved.append(
            EnterpriseFunctionModel(
                id=fid,
                label=label,
                standard_id=standard_id,
                is_custom=is_custom,
                token=token,
                usage_count=usage.get(fid, 0),
            )
        )
    return resolved


def _infer_stream_origin(
    stream_type: str,
    raw_origin: str | None,
    raw_source: str | None,
    engagement_industry: str,
) -> tuple[ProcessOrigin, str | None]:
    if raw_origin == "custom" or is_custom_stream_type(stream_type):
        return "custom", None
    if raw_origin == "copied" or (raw_source and raw_source != engagement_industry):
        return "copied", raw_source or engagement_industry
    return "native", raw_source or engagement_industry


def _to_model(
    row: EngagementRow,
    streams: list[ValueStreamRow],
    usage: dict[str, int] | None = None,
) -> EngagementModel:
    profile = load_profile(row.industry)
    usage_map = usage or {}
    enterprise_functions = _resolve_enterprise_functions(row, profile, usage_map)
    function_units = (
        [fn.id for fn in enterprise_functions]
        if row.enterprise_functions
        else (row.function_units or profile["functionUnits"])
    )
    stream_config = row.value_streams_config or profile["valueStreams"]
    config_by_type: dict[str, dict[str, Any]] = {}
    for item in stream_config:
        if not isinstance(item, dict) or not item.get("type"):
            continue
        stype = str(item["type"])
        origin, source_industry = _infer_stream_origin(
            stype,
            item.get("origin"),
            item.get("sourceIndustry"),
            row.industry,
        )
        config_by_type[stype] = {
            "label": item.get("label") or STREAM_LABELS.get(stype, stype),
            "enabled": item.get("enabled", True),
            "origin": origin,
            "sourceIndustry": source_industry,
        }

    config_types = [
        item["type"]
        for item in stream_config
        if isinstance(item, dict) and item.get("type")
    ]
    config_order = {t: i for i, t in enumerate(config_types)}
    canonical_order = {t: i for i, t in enumerate(STREAM_TYPES)}

    def _stream_key(s: ValueStreamRow) -> tuple[int, int]:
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
                origin=config_by_type.get(s.type, {}).get(
                    "origin",
                    "custom" if is_custom_stream_type(s.type) else "native",
                ),
                source_industry=config_by_type.get(s.type, {}).get(
                    "sourceIndustry",
                    None if is_custom_stream_type(s.type) else row.industry,
                ),
                baseline_id=s.baseline_id,
                baseline_loaded=s.baseline_loaded,
                approval_status=s.approval_status,
            )
            for s in sorted(streams, key=_stream_key)
        ],
        function_units=function_units,
        enterprise_functions=enterprise_functions,
        value_stream_config=[
            ValueStreamConfigModel(
                type=stype,
                label=cfg["label"],
                enabled=cfg["enabled"],
                origin=cfg["origin"],
                source_industry=cfg["sourceIndustry"],
            )
            for stype in config_types
            if (cfg := config_by_type.get(stype)) is not None
        ],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _normalize_config(
    payload: UpdateEngagementConfigRequest,
    *,
    current_row: EngagementRow,
    usage: dict[str, int],
) -> tuple[str, list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    available_industries = _available_industries()
    effective_industry = current_row.industry
    if payload.industry is not None:
        candidate = payload.industry.strip()
        if not candidate or candidate not in available_industries:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown industry vertical: {payload.industry!r}",
            )
        effective_industry = candidate

    existing_profile = load_profile(current_row.industry)
    existing_ids = {
        fn.id
        for fn in _resolve_enterprise_functions(current_row, existing_profile, usage)
    }

    normalized_functions: list[dict[str, Any]]
    normalized_units: list[str]

    if payload.enterprise_functions is not None:
        if not payload.enterprise_functions:
            raise HTTPException(
                status_code=422, detail="enterpriseFunctions must not be empty"
            )
        seen_ids: set[str] = set()
        normalized_functions = []
        for fn in payload.enterprise_functions:
            fid = (fn.id or "").strip()
            label = (fn.label or "").strip()
            if not fid:
                raise HTTPException(
                    status_code=422, detail="enterpriseFunctions.id must not be empty"
                )
            if not label:
                raise HTTPException(
                    status_code=422,
                    detail="enterpriseFunctions.label must not be empty",
                )
            if fid in seen_ids:
                raise HTTPException(
                    status_code=422, detail=f"Duplicate enterpriseFunction id: {fid}"
                )
            seen_ids.add(fid)

            if fn.is_custom:
                if not CUSTOM_FUNCTION_RE.match(fid):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Invalid custom function id: {fid}",
                    )
                standard_id = None
            else:
                if fid not in FUNCTION_UNIT_LIBRARY:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Unknown standard enterpriseFunction id: {fid}",
                    )
                standard_id = fid

            token = (fn.token or "").strip()
            if token not in VALID_FUNCTION_TOKENS:
                default_token = FUNCTION_UNIT_DEFAULTS.get(fid, {}).get(
                    "token", "fn-operations"
                )
                if token:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Unknown enterpriseFunction token: {token}",
                    )
                token = default_token

            normalized_functions.append(
                {
                    "id": fid,
                    "label": label,
                    "standardId": standard_id,
                    "isCustom": fn.is_custom,
                    "token": token,
                }
            )

        removed_in_use = [
            f"{fid} ({usage[fid]})"
            for fid in sorted(existing_ids - seen_ids)
            if usage.get(fid, 0) > 0
        ]
        if removed_in_use:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot delete enterprise functions currently referenced by steps, "
                    f"goals, actors, or participants: {', '.join(removed_in_use)}"
                ),
            )
        normalized_units = [fn["id"] for fn in normalized_functions]
    else:
        function_units = payload.function_units
        if not function_units:
            raise HTTPException(
                status_code=422, detail="functionUnits must not be empty"
            )
        if len(function_units) != len(set(function_units)):
            raise HTTPException(status_code=422, detail="functionUnits must be unique")
        invalid_units = [
            unit for unit in function_units if unit not in FUNCTION_UNIT_LIBRARY
        ]
        if invalid_units:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown functionUnits: {', '.join(invalid_units)}",
            )
        existing_by_id = {
            fn.id: fn
            for fn in _resolve_enterprise_functions(
                current_row, existing_profile, usage
            )
        }
        normalized_units = list(function_units)
        normalized_functions = []
        for unit in normalized_units:
            prev = existing_by_id.get(unit)
            defaults = FUNCTION_UNIT_DEFAULTS[unit]
            normalized_functions.append(
                {
                    "id": unit,
                    "label": prev.label if prev else defaults["label"],
                    "standardId": unit,
                    "isCustom": False,
                    "token": prev.token if prev else defaults["token"],
                }
            )

    if not payload.value_streams:
        raise HTTPException(status_code=422, detail="valueStreams must not be empty")

    normalized_streams: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    enabled_count = 0
    for item in payload.value_streams:
        stream_type = (item.type or "").strip()
        label = (item.label or "").strip()
        if not stream_type:
            raise HTTPException(
                status_code=422, detail="valueStreams.type must not be empty"
            )
        if not label:
            raise HTTPException(
                status_code=422, detail="valueStreams.label must not be empty"
            )
        if stream_type in seen_types:
            raise HTTPException(
                status_code=422, detail="valueStreams types must be unique"
            )
        seen_types.add(stream_type)

        origin: ProcessOrigin = item.origin
        source_industry: str | None = (
            item.source_industry.strip() if item.source_industry else None
        )
        if is_custom_stream_type(stream_type):
            origin = "custom"
            source_industry = None
        elif origin == "custom":
            if not is_custom_stream_type(stream_type):
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid custom process slug: {stream_type}",
                )
            source_industry = None
        elif origin == "copied":
            if not source_industry or source_industry not in available_industries:
                raise HTTPException(
                    status_code=422,
                    detail=f"Copied template requires valid sourceIndustry: {source_industry!r}",
                )
            if source_industry == effective_industry:
                origin = "native"
        else:
            origin = "native"
            source_industry = effective_industry

        if item.enabled:
            enabled_count += 1
        normalized_streams.append(
            {
                "type": stream_type,
                "label": label,
                "enabled": item.enabled,
                "origin": origin,
                "sourceIndustry": source_industry,
            }
        )

    if enabled_count < 1:
        raise HTTPException(
            status_code=422,
            detail="valueStreams must include at least one enabled stream",
        )

    return (
        effective_industry,
        normalized_units,
        normalized_functions,
        normalized_streams,
    )


def _baseline_id_for(stream_cfg: dict[str, Any], effective_industry: str) -> str:
    stype = stream_cfg["type"]
    if stream_cfg.get("origin") == "custom":
        return f"custom-{stype}"
    source = stream_cfg.get("sourceIndustry") or effective_industry
    return f"baseline-{source}-{stype}"


def _ensure_stream_rows(
    session: Session,
    engagement_id: str,
    streams_config: list[dict[str, Any]],
    *,
    effective_industry: str,
    auto_load_templates: bool = False,
) -> None:
    existing = {
        row.type: row
        for row in session.exec(
            select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
        ).all()
    }
    for cfg in streams_config:
        stream_type = cfg["type"]
        target_baseline_id = _baseline_id_for(cfg, effective_industry)
        row = existing.get(stream_type)
        if row is None:
            row = ValueStreamRow(
                id=f"stream-{stream_type}-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                type=stream_type,
                baseline_id=target_baseline_id,
                baseline_loaded=bool(auto_load_templates and cfg.get("enabled", True)),
            )
            session.add(row)
        else:
            changed = False
            if auto_load_templates and cfg.get("enabled", True):
                if not row.baseline_loaded:
                    row.baseline_loaded = True
                    changed = True
                if row.baseline_id != target_baseline_id:
                    row.baseline_id = target_baseline_id
                    changed = True
            if changed:
                session.add(row)


def _streams_for(session: Session, engagement_id: str) -> list[ValueStreamRow]:
    rows = session.exec(
        select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
    ).all()
    order = {t: i for i, t in enumerate(STREAM_TYPES)}
    return sorted(rows, key=lambda s: order.get(s.type, 99))


def _get_or_404(
    session: Session, engagement_id: str, *, lock: bool = False
) -> EngagementRow:
    row = session.get(EngagementRow, engagement_id, with_for_update=lock or None)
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


def _schedule_rows_for(session: Session, engagement_id: str) -> list[AgentScheduleRow]:
    return list(
        session.exec(
            select(AgentScheduleRow)
            .where(AgentScheduleRow.engagement_id == engagement_id)
            .order_by(AgentScheduleRow.stream_type, AgentScheduleRow.job_type)
        ).all()
    )


@router.get("", response_model=list[EngagementModel])
async def list_engagements(actor: Actor = ActorDep) -> list[EngagementModel]:
    def _load() -> list[EngagementModel]:
        # Sign-in lands here unless it began on another page. Someone on no
        # engagement yet can be recorded only here.
        record_sign_in(actor)
        with get_session() as session:
            rows = session.exec(
                select(EngagementRow)
                .where(EngagementRow.participants.contains([{"userId": actor.id}]))
                .order_by(EngagementRow.created_at.desc())
            ).all()
            return [
                _to_model(
                    row,
                    _streams_for(session, row.id),
                    _compute_function_usage(session, row.id, row),
                )
                for row in rows
            ]

    return await asyncio.to_thread(_load)


@router.post("", response_model=EngagementModel)
async def create_engagement(
    payload: CreateEngagementRequest, actor: Actor = ConsultantDep
) -> EngagementModel:
    def _create() -> EngagementModel:
        with get_session() as session:
            engagement_id = f"eng-{uuid.uuid4().hex[:8]}"
            timestamp = now_iso()
            profile = load_profile(payload.industry)
            stream_defs = [
                {
                    "type": s["type"],
                    "label": s.get("label") or STREAM_LABELS.get(s["type"], s["type"]),
                    "enabled": True,
                    "origin": "native",
                    "sourceIndustry": payload.industry,
                }
                for s in (profile["valueStreams"] or [])
                if s.get("type")
            ] or [
                {
                    "type": t,
                    "label": STREAM_LABELS[t],
                    "enabled": True,
                    "origin": "native",
                    "sourceIndustry": payload.industry,
                }
                for t in STREAM_TYPES
            ]
            enterprise_functions = _default_enterprise_functions(
                profile["functionUnits"]
            )
            row = EngagementRow(
                id=engagement_id,
                name=payload.name,
                client=payload.client,
                description=payload.description,
                industry=payload.industry,
                status="draft",
                participants=[
                    {
                        "userId": actor.id,
                        "displayName": actor.name,
                        "role": actor.role,
                    }
                ],
                function_units=profile["functionUnits"],
                enterprise_functions=enterprise_functions,
                value_streams_config=stream_defs,
                created_at=timestamp,
                updated_at=timestamp,
            )
            session.add(row)
            for stream_cfg in stream_defs:
                session.add(
                    ValueStreamRow(
                        id=f"stream-{stream_cfg['type']}-{uuid.uuid4().hex[:8]}",
                        engagement_id=engagement_id,
                        type=stream_cfg["type"],
                        baseline_id=_baseline_id_for(stream_cfg, payload.industry),
                        baseline_loaded=True,
                    )
                )
            record_audit(
                session,
                actor,
                action="engagement.created",
                artefact_type="engagement",
                artefact_id=engagement_id,
                engagement_id=engagement_id,
                detail={
                    "name": payload.name,
                    "client": payload.client,
                    "industry": payload.industry,
                },
            )
            session.commit()
            session.refresh(row)
            return _to_model(
                row,
                _streams_for(session, engagement_id),
                _compute_function_usage(session, engagement_id, row),
            )

    return await asyncio.to_thread(_create)


class ParticipantRecord(BaseModel):
    """What is stored about a person, beside their id."""

    model_config = ConfigDict(populate_by_name=True)

    display_name: str = Field(alias="displayName")
    role: Literal["consultant", "stakeholder"]
    function_units: list[str] = Field(default_factory=list, alias="functionUnits")


class ParticipantFields(ParticipantRecord):
    display_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ] = Field(alias="displayName")


class ParticipantAddRequest(ParticipantFields):
    user_id: str = Field(alias="userId")


class ParticipantChangeRequest(ParticipantFields):
    # The record the editor was opened on. If the stored one has moved on since,
    # the change is refused and not merged.
    expected: ParticipantRecord


class PersonModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    user_id: str = Field(alias="userId")
    name: str
    username: str | None
    role: str
    last_seen_at: str = Field(alias="lastSeenAt")


class PeopleModel(BaseModel):
    people: list[PersonModel]
    total: int  # how many match, shown or not


PEOPLE_SHOWN = 50
# 12 months without a sign-in hides someone from the picker, and from nothing
# else (PB-160). 366 days, so a leap year hides nobody a day early.
PICKER_WINDOW = timedelta(days=366)
PARTICIPANT_ROLES = ("consultant", "stakeholder")
PACK_NOT_CLONED = "Pack is not cloned into this engagement"


def _get_for_consultant_write(
    session: Session, engagement_id: str, actor: Actor
) -> EngagementRow:
    """The locked row, if the actor is still a consultant on it.

    The gate read the record before the lock. Whoever held it since may have
    removed or demoted this actor.
    """
    row = _get_or_404(session, engagement_id, lock=True)
    record = participant_record(row.participants, actor.id)
    if not record:
        raise HTTPException(status_code=404, detail="Engagement not found")
    if engagement_role(actor.role, record.get("role")) != "consultant":
        raise HTTPException(status_code=403, detail="Consultant role required")
    return row


def _stored_record(row: EngagementRow, user_id: str) -> dict[str, Any]:
    """The comparable part of one participant. 404 when they are not on it."""
    item = participant_record(row.participants, user_id)
    if not item:
        raise HTTPException(status_code=404, detail="Participant not found")
    return {
        "displayName": item.get("displayName"),
        "role": item.get("role"),
        "functionUnits": record_function_units(item),
    }


def _checked_record(
    session: Session, row: EngagementRow, user_id: str, wanted: ParticipantFields
) -> dict[str, Any]:
    """What to store for this person, or the reason it is refused."""
    units = list(dict.fromkeys(wanted.function_units))
    directory = {
        fn.id
        for fn in _resolve_enterprise_functions(row, load_profile(row.industry), {})
    }
    unknown = [unit for unit in units if unit not in directory]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Not in this engagement's directory: {', '.join(unknown)}",
        )
    if wanted.role == "consultant":
        person = session.get(PersonRow, user_id)
        stored = participant_record(row.participants, user_id)
        if stored.get("role") != "consultant" and (
            person is None or person.role != "consultant"
        ):
            signs_in = f"signs in as a {person.role}" if person else "has not signed in"
            raise HTTPException(
                status_code=409,
                detail=f"This person {signs_in}, so they cannot be a consultant here",
            )
    return {
        "displayName": wanted.display_name,
        "role": wanted.role,
        "functionUnits": units,
    }


def _require_a_consultant_left(
    session: Session, participants: list[dict], actor: Actor
) -> None:
    """409 unless someone on the new record can still manage the engagement.

    A recorded consultant counts if this request proved their sign-in role, or
    if they have signed in as one. A name nobody can act under does not.
    """
    recorded = {p["userId"] for p in participants if p.get("role") == "consultant"}
    if actor.id in recorded:
        return
    able = session.exec(
        select(PersonRow.id).where(
            col(PersonRow.id).in_(recorded), PersonRow.role == "consultant"
        )
    ).first()
    if able is None:
        raise HTTPException(
            status_code=409,
            detail="Another consultant who has signed in must be on this "
            "engagement first",
        )


def _save_participants(
    session: Session,
    row: EngagementRow,
    actor: Actor,
    participants: list[dict],
    *,
    action: str,
    user_id: str,
    detail: dict,
) -> EngagementModel:
    _require_a_consultant_left(session, participants, actor)
    row.participants = participants
    row.updated_at = now_iso()
    session.add(row)
    record_audit(
        session,
        actor,
        action=action,
        artefact_type="participant",
        artefact_id=user_id,
        engagement_id=row.id,
        detail=detail,
    )
    session.commit()
    session.refresh(row)
    return _to_model(
        row,
        _streams_for(session, row.id),
        _compute_function_usage(session, row.id, row),
    )


@router.get("/{engagement_id}/people", response_model=PeopleModel)
async def list_people(
    engagement_id: str,
    search: str = Query(default="", max_length=120),
    actor: Actor = ConsultantDep,
) -> PeopleModel:
    """People who signed in within PICKER_WINDOW and could be added, latest first."""

    def _load() -> PeopleModel:
        seen_since = (datetime.now(timezone.utc) - PICKER_WINDOW).isoformat()
        with get_session() as session:
            row = _get_or_404(session, engagement_id)
            here = [p.get("userId") for p in row.participants or []]
            matching = select(PersonRow).where(
                col(PersonRow.role).in_(PARTICIPANT_ROLES),
                col(PersonRow.id).not_in(here),
                col(PersonRow.last_seen_at) >= seen_since,
            )
            if search.strip():
                matching = matching.where(
                    or_(
                        col(PersonRow.name).icontains(search.strip(), autoescape=True),
                        col(PersonRow.username).icontains(
                            search.strip(), autoescape=True
                        ),
                    )
                )
            shown = session.exec(
                matching.order_by(
                    col(PersonRow.last_seen_at).desc(), PersonRow.id
                ).limit(PEOPLE_SHOWN)
            ).all()
            total = session.exec(
                select(func.count()).select_from(matching.subquery())
            ).one()
            return PeopleModel(
                people=[
                    PersonModel(
                        user_id=person.id,
                        name=person.name,
                        username=person.username,
                        role=person.role,
                        last_seen_at=person.last_seen_at,
                    )
                    for person in shown
                ],
                total=total,
            )

    return await asyncio.to_thread(_load)


@router.post("/{engagement_id}/participants", response_model=EngagementModel)
async def add_participant(
    engagement_id: str,
    payload: ParticipantAddRequest,
    actor: Actor = ConsultantDep,
) -> EngagementModel:
    """Consultant on this engagement adds one person who has signed in."""

    def _add() -> EngagementModel:
        with get_session() as session:
            row = _get_for_consultant_write(session, engagement_id, actor)
            if participant_record(row.participants, payload.user_id):
                raise HTTPException(
                    status_code=409,
                    detail="This person is already on this engagement",
                )
            person = session.get(PersonRow, payload.user_id)
            if person is None:
                raise HTTPException(
                    status_code=409, detail="This person has not signed in yet"
                )
            if person.role not in PARTICIPANT_ROLES:
                raise HTTPException(
                    status_code=409,
                    detail=f"This person signs in as {person.role}, "
                    "and cannot be added yet",
                )
            record = _checked_record(session, row, payload.user_id, payload)
            return _save_participants(
                session,
                row,
                actor,
                [*row.participants, {"userId": payload.user_id, **record}],
                action="participant.added",
                user_id=payload.user_id,
                detail=record,
            )

    return await asyncio.to_thread(_add)


@router.put(
    "/{engagement_id}/participants/{participant_id}",
    response_model=EngagementModel,
)
async def change_participant(
    engagement_id: str,
    participant_id: str,
    payload: ParticipantChangeRequest,
    actor: Actor = ConsultantDep,
) -> EngagementModel:
    """Consultant changes one person's name, role and function units."""

    def _change() -> EngagementModel:
        with get_session() as session:
            row = _get_for_consultant_write(session, engagement_id, actor)
            stored = _stored_record(row, participant_id)
            if stored != payload.expected.model_dump(by_alias=True):
                raise HTTPException(
                    status_code=409,
                    detail="This person was changed by someone else since you "
                    "opened them",
                )
            record = _checked_record(session, row, participant_id, payload)
            return _save_participants(
                session,
                row,
                actor,
                [
                    {**p, **record} if p.get("userId") == participant_id else p
                    for p in row.participants
                ],
                action="participant.changed",
                user_id=participant_id,
                detail={"from": stored, "to": record},
            )

    return await asyncio.to_thread(_change)


@router.delete(
    "/{engagement_id}/participants/{participant_id}",
    response_model=EngagementModel,
)
async def remove_participant(
    engagement_id: str,
    participant_id: str,
    actor: Actor = ConsultantDep,
) -> EngagementModel:
    """Consultant removes one person. What they wrote stays, under their name."""

    def _remove() -> EngagementModel:
        with get_session() as session:
            row = _get_for_consultant_write(session, engagement_id, actor)
            stored = _stored_record(row, participant_id)
            return _save_participants(
                session,
                row,
                actor,
                [p for p in row.participants if p.get("userId") != participant_id],
                action="participant.removed",
                user_id=participant_id,
                detail=stored,
            )

    return await asyncio.to_thread(_remove)


@router.post(
    "/{engagement_id}/packs/{pack_id}/clone",
    response_model=list[ClonedPack],
    status_code=201,
)
async def clone_template_pack(
    engagement_id: str,
    pack_id: str,
    actor: Actor = ConsultantDep,
) -> list[ClonedPack]:
    """Copy a published pack, and the packs it depends on, into the engagement."""

    def _clone() -> list[ClonedPack]:
        with get_session() as session:
            row = _get_for_consultant_write(session, engagement_id, actor)
            try:
                copied = clone_pack(session, engagement_id, pack_id, actor)
            except PackRefused as exc:
                raise HTTPException(status_code=409, detail=exc.reasons) from exc
            if copied is None:
                raise HTTPException(status_code=404, detail="Template pack not found")
            row.updated_at = now_iso()
            session.add(row)
            session.commit()
            return copied

    return await asyncio.to_thread(_clone)


@router.get("/{engagement_id}/packs", response_model=list[ClonedPack])
async def list_cloned_packs(engagement_id: str) -> list[ClonedPack]:
    def _load() -> list[ClonedPack]:
        with get_session() as session:
            return cloned_packs(session, engagement_id)

    return await asyncio.to_thread(_load)


@router.get("/{engagement_id}/packs/{pack_id}", response_model=ClonedPackContent)
async def get_cloned_pack(engagement_id: str, pack_id: str) -> ClonedPackContent:
    def _load() -> ClonedPackContent:
        with get_session() as session:
            content = cloned_pack(session, engagement_id, pack_id)
            if content is None:
                raise HTTPException(status_code=404, detail=PACK_NOT_CLONED)
            return content

    return await asyncio.to_thread(_load)


@router.delete("/{engagement_id}/packs/{pack_id}", status_code=204)
async def remove_cloned_pack(
    engagement_id: str, pack_id: str, actor: Actor = ConsultantDep
) -> None:
    """Remove one cloned pack. The template and the packs it brought stay."""

    def _remove() -> None:
        with get_session() as session:
            row = _get_for_consultant_write(session, engagement_id, actor)
            try:
                removed = remove_pack(session, engagement_id, pack_id, actor)
            except PackRefused as exc:
                raise HTTPException(status_code=409, detail=exc.reasons) from exc
            if not removed:
                raise HTTPException(status_code=404, detail=PACK_NOT_CLONED)
            row.updated_at = now_iso()
            session.add(row)
            session.commit()

    await asyncio.to_thread(_remove)


class EngagementProgressModel(BaseModel):
    """Real per-step completion, derived from artefact state (spec §10:
    the stepper shows checkmarks on complete — not positional guesses)."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    # 7-step wizard flags
    scope: bool
    current_flow: bool = Field(alias="currentFlow")
    data_model: bool = Field(alias="dataModel")
    target_state: bool = Field(alias="targetState")
    gap_analysis: bool = Field(alias="gapAnalysis")
    initiatives: bool
    handoff: bool
    # Legacy aliases preserved for existing callers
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
    def _load_db_state() -> tuple[bool, bool, bool, bool, bool, list[str]]:
        with get_session() as session:
            row = _get_or_404(session, engagement_id)
            streams = _streams_for(session, engagement_id)
            config = row.value_streams_config or []
            loaded = loaded_in_scope(config, streams)
            loaded_types = [s.type for s in loaded]
            required = set(loaded_types)

            tagged: set[str] = set()
            for state in session.exec(
                select(ProcessStateRow).where(
                    ProcessStateRow.engagement_id == engagement_id
                )
            ).all():
                if state.stream_type not in required:
                    continue
                meta = state.element_meta or {}
                if any(entry.get("functionUnit") for entry in meta.values()):
                    tagged.add(state.stream_type)
            process_done = all_streams_covered(required, tagged)

            filled: set[str] = set()
            for t_row in session.exec(
                select(TeleologyRowDB).where(
                    TeleologyRowDB.engagement_id == engagement_id
                )
            ).all():
                if t_row.stream_type not in required:
                    continue
                if t_row.goals or t_row.gaps or t_row.ambitions:
                    filled.add(t_row.stream_type)
            teleology_done = all_streams_covered(required, filled)

            initiatives_done = bool(
                session.exec(
                    select(InitiativeRow).where(
                        InitiativeRow.engagement_id == engagement_id
                    )
                ).first()
            )

            review_done = bool(loaded) and all(
                s.approval_status == "approved" for s in loaded
            )
            return (
                bool(loaded),
                process_done,
                teleology_done,
                initiatives_done,
                review_done,
                loaded_types,
            )

    (
        scope_done,
        process_done,
        teleology_done,
        initiatives_done,
        review_done,
        loaded_types,
    ) = await asyncio.to_thread(_load_db_state)

    ontology_required = {
        stream_type
        for stream_type in loaded_types
        if not is_custom_stream_type(stream_type)
    }
    ontology_covered: set[str] = set()
    for stream_type in ontology_required:
        classes = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)
        if any(c["mappedConcepts"] or c["linkedBpmnElements"] for c in classes):
            ontology_covered.add(stream_type)
    ontology_done = all_streams_covered(ontology_required, ontology_covered)

    gap_analysis_done = teleology_done and (process_done or ontology_done)

    return EngagementProgressModel(
        scope=scope_done,
        current_flow=process_done,
        data_model=ontology_done,
        target_state=teleology_done,
        gap_analysis=gap_analysis_done,
        initiatives=initiatives_done,
        handoff=review_done,
        streams=scope_done,
        process=process_done,
        ontology=ontology_done,
        teleology=teleology_done,
        connectors=False,
        review=review_done,
        first_loaded_stream=loaded_types[0] if loaded_types else None,
    )


@router.get("/{engagement_id}", response_model=EngagementModel)
async def get_engagement(
    engagement_id: str, request: Request, actor: Actor = ActorDep
) -> EngagementModel:
    def _load() -> EngagementModel:
        # Signing in from a saved link lands here and not on the list. `actor`
        # may carry a lower role for this engagement, so it is not recorded.
        record_sign_in(actor_from_request(request))
        with get_session() as session:
            row = _get_or_404(session, engagement_id)
            return _to_model(
                row,
                _streams_for(session, engagement_id),
                _compute_function_usage(session, engagement_id, row),
            )

    return await asyncio.to_thread(_load)


@router.patch(
    "/{engagement_id}/config",
    response_model=EngagementModel,
)
async def update_engagement_config(
    engagement_id: str,
    payload: UpdateEngagementConfigRequest,
    actor: Actor = ActorDep,
) -> EngagementModel:
    require_consultant(actor)

    def _update() -> EngagementModel:
        with get_session() as session:
            # Locked: a function being given to someone may not leave (PB-139).
            row = _get_or_404(session, engagement_id, lock=True)
            usage = _compute_function_usage(session, engagement_id, row)
            (
                effective_industry,
                normalized_units,
                normalized_functions,
                normalized_streams,
            ) = _normalize_config(payload, current_row=row, usage=usage)

            previous_sources = {
                item["type"]: item.get("sourceIndustry") or row.industry
                for item in (row.value_streams_config or [])
                if isinstance(item, dict) and item.get("type")
            }

            row.industry = effective_industry
            row.function_units = normalized_units
            row.enterprise_functions = normalized_functions
            row.value_streams_config = normalized_streams
            row.updated_at = now_iso()

            _ensure_stream_rows(
                session,
                engagement_id,
                normalized_streams,
                effective_industry=effective_industry,
                auto_load_templates=payload.auto_load_templates,
            )

            # If a template's source vertical changed and the process has not been
            # edited or commented on yet, drop the untouched cached XML so the next
            # Step 2 open seeds from the newly chosen vertical template.
            if payload.auto_load_templates:
                for stream_cfg in normalized_streams:
                    stype = stream_cfg["type"]
                    next_source = stream_cfg.get("sourceIndustry")
                    if previous_sources.get(stype) != next_source:
                        state_row = session.get(ProcessStateRow, (engagement_id, stype))
                        if state_row and not (state_row.element_meta or {}):
                            has_comments = session.exec(
                                select(CommentRow).where(
                                    CommentRow.engagement_id == engagement_id,
                                    CommentRow.stream_type == stype,
                                )
                            ).first()
                            if not has_comments:
                                session.delete(state_row)

            session.add(row)
            record_audit(
                session,
                actor,
                action="engagement.config_updated",
                artefact_type="engagement",
                artefact_id=engagement_id,
                engagement_id=engagement_id,
                detail={
                    "industry": effective_industry,
                    "functionUnits": normalized_units,
                    "enterpriseFunctions": normalized_functions,
                    "valueStreams": normalized_streams,
                    "autoLoadTemplates": payload.auto_load_templates,
                },
            )
            session.commit()
            session.refresh(row)
            return _to_model(
                row,
                _streams_for(session, engagement_id),
                _compute_function_usage(session, engagement_id, row),
            )

    return await asyncio.to_thread(_update)


@router.get(
    "/{engagement_id}/agent-schedules",
    response_model=list[AgentScheduleModel],
)
def list_agent_schedules(
    engagement_id: str, actor: Actor = ActorDep
) -> list[AgentScheduleModel]:
    with get_session() as session:
        _get_or_404(session, engagement_id)
        return [
            _schedule_to_model(row)
            for row in _schedule_rows_for(session, engagement_id)
        ]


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
        return [
            _schedule_to_model(row)
            for row in _schedule_rows_for(session, engagement_id)
        ]


@router.post(
    "/{engagement_id}/streams/{stream_type}/load-baseline",
    response_model=EngagementModel,
)
async def load_baseline(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> EngagementModel:
    def _load() -> EngagementModel:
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
            return _to_model(
                row,
                _streams_for(session, engagement_id),
                _compute_function_usage(session, engagement_id, row),
            )

    return await asyncio.to_thread(_load)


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
        return _to_model(
            row,
            _streams_for(session, engagement_id),
            _compute_function_usage(session, engagement_id, row),
        )


def _stream_types_to_clear(
    session, engagement_id: str, row: EngagementRow
) -> list[str]:
    """Every stream type this engagement could own a graph for.

    The five generic types, plus whatever its own config and stream rows name,
    so a custom stream is included. Collected before the rows are deleted,
    because afterwards there is nothing left to read them from.
    """
    found: set[str] = set(STREAM_TYPES)
    for item in row.value_streams_config or []:
        if isinstance(item, dict):
            stream_type = item.get("type")
            if isinstance(stream_type, str) and stream_type.strip():
                found.add(stream_type)
    for stream in session.exec(
        select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
    ).all():
        if stream.type:
            found.add(stream.type)
    return sorted(found)


async def _clear_engagement_graphs(
    engagement_id: str, stream_types: list[str]
) -> tuple[list[str], bool]:
    """Clear this engagement's graphs.

    Returns the graphs that would not clear, and whether the store could be
    listed. "Nothing failed" and "nothing was listed" are different answers,
    so the caller gets both rather than one list standing for both.

    The known names go first, so a store that cannot be listed still loses its
    stream and seeds graphs. Then the store is asked what it still holds under
    this engagement's prefix, which catches a graph whose stream row was
    already gone. Each graph is attempted once, so a name that appears in both
    is reported once.
    """
    targets = [fuseki.graph_uri(engagement_id, t) for t in stream_types]
    targets.append(fuseki.seeds_graph_uri(engagement_id))

    failed: list[str] = []
    attempted: set[str] = set()

    async def clear(graph_uri: str) -> None:
        if graph_uri in attempted:
            return
        attempted.add(graph_uri)
        try:
            await fuseki.clear_graph(graph_uri)
        except Exception:
            logger.warning(
                "fuseki clear failed for %s graph %s",
                engagement_id,
                graph_uri,
                exc_info=True,
            )
            failed.append(graph_uri)

    for graph_uri in targets:
        await clear(graph_uri)

    try:
        remaining = await fuseki.engagement_graph_uris(engagement_id)
    except Exception:
        logger.warning(
            "fuseki graph listing failed for %s", engagement_id, exc_info=True
        )
        return failed, False

    for graph_uri in remaining:
        await clear(graph_uri)

    return failed, True


async def clear_graphs_left_behind() -> list[str]:
    """Clear graphs of deleted engagements; returns the ones it cleared.

    Run at startup, for a delete that did not reach the store: Fuseki was down,
    or the API stopped in between. Graphs are stored (PB-155), so nothing else
    removes them. It acts only on a delete the audit trail records, never on "no
    such row": an API on an empty database must not wipe every data model.
    """

    def _deleted_engagements() -> list[str]:
        with get_session() as session:
            return list(
                session.exec(
                    select(AuditEventRow.engagement_id)
                    .where(
                        AuditEventRow.action == "engagement.deleted",
                        col(AuditEventRow.engagement_id).not_in(
                            select(EngagementRow.id)
                        ),
                    )
                    .distinct()
                ).all()
            )

    cleared: list[str] = []
    deleted = await asyncio.to_thread(_deleted_engagements)
    if not deleted:
        return cleared
    for graph_uri in await fuseki.list_graph_uris():
        if any(is_engagement_graph(graph_uri, gone) for gone in deleted):
            await fuseki.clear_graph(graph_uri)
            cleared.append(graph_uri)
    return cleared


@router.delete("/{engagement_id}", status_code=204)
async def delete_engagement(engagement_id: str, actor: Actor = ConsultantDep) -> None:
    """Delete engagement and all child rows (FK-first). Audit events are kept;
    engagement.deleted is recorded before removal.

    The graphs are cleared afterwards: the engagement's stream graphs including
    any custom stream, its seeds graph, and anything else the store still holds
    under its prefix. A clear that fails is logged and named in an
    `engagement.graphs_not_cleared` audit event, and the next startup clears it
    (`clear_graphs_left_behind`) — the engagement itself is
    already gone by then, so this still answers 204, and the leftover is a
    cleanup fact an operator can find rather than a delete that failed.
    """

    def _delete_rows() -> list[str]:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            row = _get_or_404(session, engagement_id)
            stream_types = _stream_types_to_clear(session, engagement_id, row)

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
                    select(MethodParamRow).where(MethodParamRow.method_id == method.id)
                ).all():
                    session.delete(param)
                session.delete(method)
            for actor_row in session.exec(
                select(ActorRow).where(ActorRow.engagement_id == engagement_id)
            ).all():
                session.delete(actor_row)
            for schedule in session.exec(
                select(AgentScheduleRow).where(
                    AgentScheduleRow.engagement_id == engagement_id
                )
            ).all():
                session.delete(schedule)

            session.flush()
            session.delete(row)
            session.commit()
            return stream_types

    stream_types = await asyncio.to_thread(_delete_rows)

    left_behind, listed = await _clear_engagement_graphs(engagement_id, stream_types)
    if left_behind or not listed:

        def _record_leftover():
            # PB-132: in a thread, so a slow DB call cannot stop the whole API.
            with get_session() as session:
                record_audit(
                    session,
                    actor,
                    action="engagement.graphs_not_cleared",
                    artefact_type="engagement",
                    artefact_id=engagement_id,
                    engagement_id=engagement_id,
                    detail={
                        "graphs": left_behind,
                        "listed": listed,
                        "prefix": engagement_graph_prefix(engagement_id),
                    },
                )
                session.commit()

        await asyncio.to_thread(_record_leftover)
