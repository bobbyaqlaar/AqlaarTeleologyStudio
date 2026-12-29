"""Actor–Method process model API (Phase 1).

Actors own typed methods; a process is an ordered sequence of method invocations
with input/output variable bindings, validated as a dataflow against initialised
globals. The BPMN diagram is generated from the steps. See
docs/superpowers/specs/2026-07-13-actor-method-process-model-design.md.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from xml.etree import ElementTree as ET

from audit import Actor, ActorDep
from bpmn_utils import _BPMN_NS, extract_baseline_task_units
from db import get_session, now_iso
from db_models import (
    ActorRow,
    EngagementRow,
    MethodParamRow,
    MethodRow,
    ProcessGlobalRow,
    ProcessStateRow,
    ProcessStepRow,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from membership import gate_engagement_access, require_member_engagement
from fuseki_client import FusekiClient
from process_model_bpmn import generate_bpmn
from process_validation import validate_process
from profiles import FUNCTION_UNIT_LIBRARY
from pydantic import BaseModel, ConfigDict, Field
from scope import require_consultant
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, select
from stream_ids import is_custom_stream_type, validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/process-model",
    tags=["process-model"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()

_Row = TypeVar("_Row", ProcessStepRow, ProcessGlobalRow)


# --- schemas -------------------------------------------------------------


class ParamModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    direction: str
    name: str
    concept_uri: str = Field(alias="conceptUri")
    concept_label: str | None = Field(default=None, alias="conceptLabel")
    required: bool = True
    seq: int = 0


class ActorModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str | None = Field(default=None, alias="engagementId")
    name: str
    kind: str
    function_unit: str = Field(alias="functionUnit")
    description: str | None = None


class CreateActorRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    kind: str = "role"
    function_unit: str = Field(alias="functionUnit")
    description: str | None = None
    engagement_id: str | None = Field(default=None, alias="engagementId")


class MethodModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    actor_id: str = Field(alias="actorId")
    engagement_id: str | None = Field(default=None, alias="engagementId")
    name: str
    description: str | None = None
    params: list[ParamModel] = []


class CreateMethodRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    actor_id: str = Field(alias="actorId")
    name: str
    description: str | None = None
    engagement_id: str | None = Field(default=None, alias="engagementId")
    params: list[ParamModel] = []


class StepModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    method_id: str = Field(alias="methodId")
    seq: int
    input_bindings: dict = Field(default_factory=dict, alias="inputBindings")
    output_bindings: dict = Field(default_factory=dict, alias="outputBindings")
    label: str | None = None
    method: MethodModel | None = None


class CreateStepRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    method_id: str = Field(alias="methodId")
    seq: int | None = None
    input_bindings: dict = Field(default_factory=dict, alias="inputBindings")
    output_bindings: dict = Field(default_factory=dict, alias="outputBindings")
    label: str | None = None


class UpdateStepRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    seq: int | None = None
    input_bindings: dict | None = Field(default=None, alias="inputBindings")
    output_bindings: dict | None = Field(default=None, alias="outputBindings")
    label: str | None = None


class GlobalModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    name: str
    concept_uri: str = Field(alias="conceptUri")
    concept_label: str | None = Field(default=None, alias="conceptLabel")
    initial_value: str | None = Field(default=None, alias="initialValue")


class CreateGlobalRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    concept_uri: str = Field(alias="conceptUri")
    concept_label: str | None = Field(default=None, alias="conceptLabel")
    initial_value: str | None = Field(default=None, alias="initialValue")


class ProcessModelResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    steps: list[StepModel]
    globals: list[GlobalModel]
    problems: list[dict]
    # Both required, deliberately: there is one construction site, and a default
    # of True would fail OPEN the day a second one forgets them.
    steps_editable: bool = Field(alias="stepsEditable")
    steps_blocked_reason: str | None = Field(alias="stepsBlockedReason")


# --- helpers -------------------------------------------------------------


# What a straight line of steps can hold. generate_bpmn emits exactly these
# three flow nodes, plus laneSet and sequenceFlow, which are not flow nodes.
_STEPS_CAN_HOLD = frozenset({"task", "startEvent", "endEvent"})
_NOT_FLOW_NODES = frozenset(
    {
        "laneSet",
        "sequenceFlow",
        "documentation",
        "extensionElements",
        "association",
        "textAnnotation",
        "group",
        "dataObject",
        "dataObjectReference",
        "dataStoreReference",
        "property",
    }
)
_UNREADABLE = "unreadable"


def bpmn_non_representable_nodes(xml: str) -> list[str]:
    """Local tag names in the stored diagram that the Steps list cannot hold.

    Empty list means a step edit can regenerate the diagram without losing
    anything. Anything in the list means regenerating would delete it, because
    generate_bpmn emits a start event, N tasks in a line and an end event and
    nothing else.

    Fails CLOSED. A diagram that will not parse, and any element neither in
    _STEPS_CAN_HOLD nor in _NOT_FLOW_NODES, counts as non-representable: being
    wrong the other way destroys captured work, which is what this guard
    exists to stop. An empty diagram is NOT a block — there is nothing to lose.

    Reads the namespace from bpmn_utils rather than restating it; that module
    owns BPMN parsing for the API and is outside this design's scope globs, so
    it is imported, not edited (`single-source-of-truth`).
    """
    if not (xml or "").strip():
        return []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return [_UNREADABLE]
    process = root.find(f"{{{_BPMN_NS}}}process")
    if process is None:
        return [_UNREADABLE]
    found: list[str] = []
    for child in process:
        tag = child.tag.split("}")[-1]
        if tag in _STEPS_CAN_HOLD or tag in _NOT_FLOW_NODES:
            continue
        if tag not in found:
            found.append(tag)
    return found


def bpmn_has_non_task_flow_nodes(xml: str) -> bool:
    """True when a step edit would flatten something the diagram holds."""
    return bool(bpmn_non_representable_nodes(xml))


def _steps_blocked_reason(xml: str) -> str | None:
    """The sentence the Steps tab shows, or None when editing is allowed."""
    blockers = bpmn_non_representable_nodes(xml)
    if not blockers:
        return None
    if blockers == [_UNREADABLE]:
        return (
            "The stored diagram could not be read, so editing steps here would "
            "replace it. Open the BPMN tab."
        )
    return (
        "This diagram has elements the Steps list cannot represent "
        f"({', '.join(blockers)}). Editing steps would delete them. "
        "Edit it on the BPMN tab."
    )


def _params_for(session, method_id: str) -> list[ParamModel]:
    rows = session.exec(
        select(MethodParamRow).where(MethodParamRow.method_id == method_id)
    ).all()
    rows.sort(key=lambda p: (p.direction, p.seq))
    return [
        ParamModel(
            direction=p.direction,
            name=p.name,
            concept_uri=p.concept_uri,
            concept_label=p.concept_label,
            required=p.required,
            seq=p.seq,
        )
        for p in rows
    ]


def _method_model(session, row: MethodRow) -> MethodModel:
    return MethodModel(
        id=row.id,
        actor_id=row.actor_id,
        engagement_id=row.engagement_id,
        name=row.name,
        description=row.description,
        params=_params_for(session, row.id),
    )


def _method_dict(model: MethodModel) -> dict:
    """Shape the validation engine expects."""
    return {
        "name": model.name,
        "inputs": [
            {
                "name": p.name,
                "concept_uri": p.concept_uri,
                "concept_label": p.concept_label,
                "required": p.required,
            }
            for p in model.params
            if p.direction == "input"
        ],
        "outputs": [
            {
                "name": p.name,
                "concept_uri": p.concept_uri,
                "concept_label": p.concept_label,
            }
            for p in model.params
            if p.direction == "output"
        ],
    }


# --- actors --------------------------------------------------------------


@router.get("/actors", response_model=list[ActorModel])
def list_actors(
    engagement_id: str | None = Query(default=None, alias="engagementId"),
    actor: Actor = ActorDep,
):
    with get_session() as session:
        stmt = select(ActorRow)
        rows = session.exec(stmt).all()
        rows = [
            r
            for r in rows
            if r.engagement_id is None
            or (engagement_id is not None and r.engagement_id == engagement_id)
        ]
        return [
            ActorModel(
                id=r.id,
                engagement_id=r.engagement_id,
                name=r.name,
                kind=r.kind,
                function_unit=r.function_unit,
                description=r.description,
            )
            for r in sorted(rows, key=lambda r: (r.function_unit, r.name))
        ]


def _allowed_function_units(session, engagement_id: str | None) -> set[str]:
    allowed = set(FUNCTION_UNIT_LIBRARY)
    if engagement_id:
        engagement = session.get(EngagementRow, engagement_id)
        if engagement and isinstance(engagement.enterprise_functions, list):
            for entry in engagement.enterprise_functions:
                if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                    allowed.add(entry["id"])
    return allowed


def _resolve_baseline_industry(engagement: EngagementRow, stream_type: str) -> str:
    cfg = next(
        (
            item
            for item in (engagement.value_streams_config or [])
            if isinstance(item, dict) and item.get("type") == stream_type
        ),
        None,
    )
    if cfg and cfg.get("origin") == "copied" and cfg.get("sourceIndustry"):
        return str(cfg["sourceIndustry"])
    return engagement.industry


@router.post("/actors", response_model=ActorModel)
async def create_actor(payload: CreateActorRequest, actor: Actor = ActorDep):
    require_consultant(actor, "Only consultants may manage process-model actors")

    def _create() -> ActorModel:
        with get_session() as session:
            allowed = _allowed_function_units(session, payload.engagement_id)
            if payload.function_unit not in allowed:
                raise HTTPException(
                    status_code=400,
                    detail="functionUnit must be a standard unit or a custom Enterprise Function declared on this engagement",
                )
            row = ActorRow(
                id=f"actor-{uuid.uuid4().hex[:8]}",
                engagement_id=payload.engagement_id,
                name=payload.name,
                kind=payload.kind,
                function_unit=payload.function_unit,
                description=payload.description,
                created_at=now_iso(),
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return ActorModel(
                id=row.id,
                engagement_id=row.engagement_id,
                name=row.name,
                kind=row.kind,
                function_unit=row.function_unit,
                description=row.description,
            )

    return await asyncio.to_thread(_create)


@router.delete("/actors/{actor_id}", status_code=204)
def delete_actor(actor_id: str, actor: Actor = ActorDep):
    refusal = "Only consultants may manage process-model actors"
    require_consultant(actor, refusal)
    with get_session() as session:
        row = session.get(ActorRow, actor_id)
        if row is None:
            return
        if row.engagement_id:
            actor = require_member_engagement(session, row.engagement_id, actor)
            require_consultant(actor, refusal)
        session.delete(row)
        session.commit()


# --- methods -------------------------------------------------------------


@router.get("/methods", response_model=list[MethodModel])
def list_methods(
    engagement_id: str | None = Query(default=None, alias="engagementId"),
    actor_id: str | None = Query(default=None, alias="actorId"),
    actor: Actor = ActorDep,
):
    with get_session() as session:
        rows = session.exec(select(MethodRow)).all()
        rows = [
            r
            for r in rows
            if (
                r.engagement_id is None
                or (engagement_id is not None and r.engagement_id == engagement_id)
            )
            and (actor_id is None or r.actor_id == actor_id)
        ]
        return [_method_model(session, r) for r in sorted(rows, key=lambda r: r.name)]


@router.post("/methods", response_model=MethodModel)
def create_method(payload: CreateMethodRequest, actor: Actor = ActorDep):
    require_consultant(actor, "Only consultants may manage process-model methods")
    with get_session() as session:
        if not _usable_in(
            session.get(ActorRow, payload.actor_id), payload.engagement_id
        ):
            raise HTTPException(status_code=404, detail="Actor not found")
        method_id = f"method-{uuid.uuid4().hex[:8]}"
        session.add(
            MethodRow(
                id=method_id,
                actor_id=payload.actor_id,
                engagement_id=payload.engagement_id,
                name=payload.name,
                description=payload.description,
                created_at=now_iso(),
            )
        )
        session.flush()  # method must exist before its FK-linked params insert
        for index, param in enumerate(payload.params):
            session.add(
                MethodParamRow(
                    id=f"param-{uuid.uuid4().hex[:8]}",
                    method_id=method_id,
                    direction=param.direction,
                    name=param.name,
                    concept_uri=param.concept_uri,
                    concept_label=param.concept_label,
                    required=param.required,
                    seq=param.seq or index,
                )
            )
        session.commit()
        return _method_model(session, session.get(MethodRow, method_id))


@router.delete("/methods/{method_id}", status_code=204)
def delete_method(method_id: str, actor: Actor = ActorDep):
    refusal = "Only consultants may manage process-model methods"
    require_consultant(actor, refusal)
    with get_session() as session:
        row = session.get(MethodRow, method_id)
        if row is None:
            return
        if row.engagement_id:
            actor = require_member_engagement(session, row.engagement_id, actor)
            require_consultant(actor, refusal)
        for param in session.exec(
            select(MethodParamRow).where(MethodParamRow.method_id == method_id)
        ).all():
            session.delete(param)
        session.delete(row)
        session.commit()


# --- process (steps + globals + validation) ------------------------------


def _in_process(
    session: Session,
    kind: type[_Row],
    row_id: str,
    engagement_id: str,
    stream_type: str,
) -> _Row | None:
    """The step or variable, or nothing when it is not in this process (PB-166).

    The gate checked the engagement in the address, not this id. A row of another
    engagement must look exactly like one that does not exist.
    """
    row = session.get(kind, row_id)
    if row and (row.engagement_id, row.stream_type) == (engagement_id, stream_type):
        return row
    return None


def _usable_in(row: ActorRow | MethodRow | None, engagement_id: str | None) -> bool:
    """A shared actor or method, or this engagement's own (PB-166)."""
    return row is not None and row.engagement_id in (None, engagement_id)


def _steps_for(session, engagement_id: str, stream_type: str) -> list[ProcessStepRow]:
    rows = session.exec(
        select(ProcessStepRow).where(
            ProcessStepRow.engagement_id == engagement_id,
            ProcessStepRow.stream_type == stream_type,
        )
    ).all()
    return sorted(rows, key=lambda s: s.seq)


def _globals_for(
    session, engagement_id: str, stream_type: str
) -> list[ProcessGlobalRow]:
    return session.exec(
        select(ProcessGlobalRow).where(
            ProcessGlobalRow.engagement_id == engagement_id,
            ProcessGlobalRow.stream_type == stream_type,
        )
    ).all()


@dataclass(frozen=True)
class _LoadedModel:
    """What _build_response needs from the database, read before any await."""

    step_models: list[StepModel]
    global_models: list[GlobalModel]
    method_models: dict[str, MethodModel]
    concept_uris: list[str]
    steps: list[dict]
    globals_: list[dict]
    blocked_reason: str | None


def _load_model(session, engagement_id: str, stream_type: str) -> _LoadedModel:
    """Every DB read the response needs, as plain data (PB-132: runs in a thread)."""
    step_rows = _steps_for(session, engagement_id, stream_type)
    global_rows = _globals_for(session, engagement_id, stream_type)

    method_models: dict[str, MethodModel] = {}
    step_models: list[StepModel] = []
    for row in step_rows:
        method_row = session.get(MethodRow, row.method_id)
        method_model = _method_model(session, method_row) if method_row else None
        if method_model:
            method_models[row.method_id] = method_model
        step_models.append(
            StepModel(
                id=row.id,
                engagement_id=row.engagement_id,
                stream_type=row.stream_type,
                method_id=row.method_id,
                seq=row.seq,
                input_bindings=row.input_bindings or {},
                output_bindings=row.output_bindings or {},
                label=row.label,
                method=method_model,
            )
        )

    global_models = [
        GlobalModel(
            id=g.id,
            engagement_id=g.engagement_id,
            stream_type=g.stream_type,
            name=g.name,
            concept_uri=g.concept_uri,
            concept_label=g.concept_label,
            initial_value=g.initial_value,
        )
        for g in global_rows
    ]

    # Ontology subtype closure: a variable typed by a subclass satisfies an input
    # expecting the superclass. Best-effort via Fuseki; exact-match if unavailable.
    concept_uris: list[str] = [g.concept_uri for g in global_rows]
    for model in method_models.values():
        concept_uris.extend(p.concept_uri for p in model.params)
    state_row = session.get(ProcessStateRow, (engagement_id, stream_type))
    return _LoadedModel(
        step_models=step_models,
        global_models=global_models,
        method_models=method_models,
        concept_uris=concept_uris,
        steps=[
            {
                "id": s.id,
                "seq": s.seq,
                "method_id": s.method_id,
                "input_bindings": s.input_bindings or {},
                "output_bindings": s.output_bindings or {},
            }
            for s in step_rows
        ],
        globals_=[{"name": g.name, "concept_uri": g.concept_uri} for g in global_rows],
        blocked_reason=_steps_blocked_reason(state_row.bpmn_xml if state_row else ""),
    )


async def _build_response(
    engagement_id: str,
    stream_type: str,
    write: Callable[[Session], None] | None = None,
) -> ProcessModelResponse:
    """Run ``write`` then load, in one session in a thread; then ask Fuseki.

    PB-132: the session used to stay open across ``await fuseki.ancestor_map``
    on the event loop, so every DB call here stopped the whole API. ``write``
    keeps each editing route's mutation and commit in the same session as the
    read that follows it, as before.
    """

    def _write_then_load() -> _LoadedModel:
        with get_session() as session:
            if write is not None:
                write(session)
            return _load_model(session, engagement_id, stream_type)

    loaded = await asyncio.to_thread(_write_then_load)
    ancestors = await fuseki.ancestor_map(engagement_id, loaded.concept_uris)

    def is_a(actual: str, expected: str) -> bool:
        return actual == expected or expected in ancestors.get(actual, set())

    problems = validate_process(
        steps=loaded.steps,
        methods={mid: _method_dict(m) for mid, m in loaded.method_models.items()},
        globals_=loaded.globals_,
        is_a=is_a,
    )
    return ProcessModelResponse(
        steps=loaded.step_models,
        globals=loaded.global_models,
        problems=problems,
        steps_editable=loaded.blocked_reason is None,
        steps_blocked_reason=loaded.blocked_reason,
    )


@router.get("/{engagement_id}/{stream_type}", response_model=ProcessModelResponse)
async def get_process_model(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> ProcessModelResponse:
    validate_stream_or_custom(stream_type)
    return await _build_response(engagement_id, stream_type)


@router.get("/{engagement_id}/{stream_type}/validate")
async def validate(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> dict:
    validate_stream_or_custom(stream_type)
    response = await _build_response(engagement_id, stream_type)
    errors = [p for p in response.problems if p.get("severity") != "warning"]
    warnings = [p for p in response.problems if p.get("severity") == "warning"]
    return {
        "valid": not errors,
        "errors": len(errors),
        "warnings": len(warnings),
        "problems": response.problems,
    }


@router.get("/{engagement_id}/{stream_type}/bpmn")
async def get_generated_bpmn(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> Response:
    del actor  # auth gate only
    validate_stream_or_custom(stream_type)

    def _run() -> str:
        with get_session() as session:
            return generate_bpmn(
                stream_type, _step_dicts_for_bpmn(session, engagement_id, stream_type)
            )

    xml = await asyncio.to_thread(_run)
    return Response(content=xml, media_type="application/xml")


@router.post(
    "/{engagement_id}/{stream_type}/steps", response_model=ProcessModelResponse
)
async def add_step(
    engagement_id: str,
    stream_type: str,
    payload: CreateStepRequest,
    actor: Actor = ActorDep,
) -> ProcessModelResponse:
    require_consultant(actor, "Only consultants may edit the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        _lock_steps(session, engagement_id)
        if not _usable_in(session.get(MethodRow, payload.method_id), engagement_id):
            raise HTTPException(status_code=404, detail="Method not found")
        existing = _steps_for(session, engagement_id, stream_type)
        seq = (
            payload.seq
            if payload.seq is not None
            else (max((s.seq for s in existing), default=-1) + 1)
        )
        session.add(
            ProcessStepRow(
                id=f"step-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                stream_type=stream_type,
                method_id=payload.method_id,
                seq=seq,
                input_bindings=payload.input_bindings,
                output_bindings=payload.output_bindings,
                label=payload.label,
            )
        )
        session.flush()
        _persist_generated_bpmn(session, engagement_id, stream_type)
        session.commit()

    return await _build_response(engagement_id, stream_type, _write)


@router.patch(
    "/{engagement_id}/{stream_type}/steps/{step_id}",
    response_model=ProcessModelResponse,
)
async def update_step(
    engagement_id: str,
    stream_type: str,
    step_id: str,
    payload: UpdateStepRequest,
    actor: Actor = ActorDep,
) -> ProcessModelResponse:
    require_consultant(actor, "Only consultants may edit the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        _lock_steps(session, engagement_id)
        row = _in_process(session, ProcessStepRow, step_id, engagement_id, stream_type)
        if not row:
            raise HTTPException(status_code=404, detail="Step not found")
        if payload.seq is not None:
            row.seq = payload.seq
        if payload.input_bindings is not None:
            row.input_bindings = payload.input_bindings
        if payload.output_bindings is not None:
            row.output_bindings = payload.output_bindings
        if payload.label is not None:
            row.label = payload.label
        session.add(row)
        session.flush()
        _persist_generated_bpmn(session, engagement_id, stream_type)
        session.commit()

    return await _build_response(engagement_id, stream_type, _write)


@router.delete(
    "/{engagement_id}/{stream_type}/steps/{step_id}",
    response_model=ProcessModelResponse,
)
async def delete_step(
    engagement_id: str,
    stream_type: str,
    step_id: str,
    actor: Actor = ActorDep,
) -> ProcessModelResponse:
    require_consultant(actor, "Only consultants may edit the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        _lock_steps(session, engagement_id)
        row = _in_process(session, ProcessStepRow, step_id, engagement_id, stream_type)
        if row:
            session.delete(row)
            session.flush()
            _persist_generated_bpmn(session, engagement_id, stream_type)
            session.commit()

    return await _build_response(engagement_id, stream_type, _write)


@router.post(
    "/{engagement_id}/{stream_type}/globals", response_model=ProcessModelResponse
)
async def add_global(
    engagement_id: str,
    stream_type: str,
    payload: CreateGlobalRequest,
    actor: Actor = ActorDep,
) -> ProcessModelResponse:
    require_consultant(actor, "Only consultants may edit the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        session.add(
            ProcessGlobalRow(
                id=f"global-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                stream_type=stream_type,
                name=payload.name,
                concept_uri=payload.concept_uri,
                concept_label=payload.concept_label,
                initial_value=payload.initial_value,
            )
        )
        session.commit()

    return await _build_response(engagement_id, stream_type, _write)


@router.delete(
    "/{engagement_id}/{stream_type}/globals/{global_id}",
    response_model=ProcessModelResponse,
)
async def delete_global(
    engagement_id: str,
    stream_type: str,
    global_id: str,
    actor: Actor = ActorDep,
) -> ProcessModelResponse:
    require_consultant(actor, "Only consultants may edit the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        row = _in_process(
            session, ProcessGlobalRow, global_id, engagement_id, stream_type
        )
        if row:
            session.delete(row)
            session.commit()

    return await _build_response(engagement_id, stream_type, _write)


# --- Phase 2: seed the process model from BPMN tasks ---------------------


def _step_dicts_for_bpmn(session, engagement_id: str, stream_type: str) -> list[dict]:
    step_rows = _steps_for(session, engagement_id, stream_type)
    steps: list[dict] = []
    for row in step_rows:
        method = session.get(MethodRow, row.method_id)
        actor_row = session.get(ActorRow, method.actor_id) if method else None
        steps.append(
            {
                "id": row.id,
                "name": row.label or (method.name if method else row.method_id),
                "function_unit": actor_row.function_unit if actor_row else "operations",
            }
        )
    return steps


def _lock_steps(session: Session, engagement_id: str) -> EngagementRow:
    """Take turns with every other step write on this engagement (PB-165).

    Call it before reading any step. Two writes that each read before the other
    committed doubled the steps, or drew a diagram without the other's step.
    NO KEY UPDATE (`key_share`): a first visit inserts rows that point at the
    engagement, and under FOR UPDATE the two could deadlock.
    """
    engagement = session.get(
        EngagementRow, engagement_id, with_for_update={"key_share": True}
    )
    if not engagement:
        raise HTTPException(status_code=404, detail="Engagement not found")
    return engagement


def _persist_generated_bpmn(session, engagement_id: str, stream_type: str) -> None:
    """Write generated BPMN into process_states (file of record). Keeps element_meta."""
    xml = generate_bpmn(
        stream_type, _step_dicts_for_bpmn(session, engagement_id, stream_type)
    )
    # A first visit stores this row without the engagement lock (PB-165).
    drawn = {"bpmn_xml": xml, "updated_at": now_iso()}
    session.execute(
        insert(ProcessStateRow)
        .values(
            engagement_id=engagement_id,
            stream_type=stream_type,
            element_meta={},
            **drawn,
        )
        .on_conflict_do_update(
            index_elements=["engagement_id", "stream_type"], set_=drawn
        )
    )


def _seed_from_tasks(
    session,
    engagement_id: str,
    stream_type: str,
    tasks: list[tuple[str, str]],
) -> None:
    """Replace stream steps from (name, function_unit) task list. Caller commits."""
    old_steps = _steps_for(session, engagement_id, stream_type)
    old_method_ids = [s.method_id for s in old_steps]
    for step in old_steps:
        session.delete(step)
    for mid in old_method_ids:
        method = session.get(MethodRow, mid)
        if method and method.engagement_id == engagement_id:
            for param in session.exec(
                select(MethodParamRow).where(MethodParamRow.method_id == mid)
            ).all():
                session.delete(param)
            session.delete(method)
    session.flush()

    existing_actors = session.exec(
        select(ActorRow).where(ActorRow.engagement_id == engagement_id)
    ).all()
    actor_by_unit = {
        a.function_unit: a.id
        for a in existing_actors
        if a.kind == "role" and a.name == f"{a.function_unit} function"
    }
    for _name, unit in tasks:
        if unit not in actor_by_unit:
            actor_id = f"actor-{uuid.uuid4().hex[:8]}"
            session.add(
                ActorRow(
                    id=actor_id,
                    engagement_id=engagement_id,
                    name=f"{unit} function",
                    kind="role",
                    function_unit=unit,
                    description="Seeded from baseline",
                    created_at=now_iso(),
                )
            )
            actor_by_unit[unit] = actor_id
    session.flush()

    method_ids: list[str] = []
    for name, unit in tasks:
        mid = f"method-{uuid.uuid4().hex[:8]}"
        session.add(
            MethodRow(
                id=mid,
                actor_id=actor_by_unit[unit],
                engagement_id=engagement_id,
                name=name,
                description=None,
                created_at=now_iso(),
            )
        )
        method_ids.append(mid)
    session.flush()
    for seq, (mid, (name, _unit)) in enumerate(zip(method_ids, tasks)):
        session.add(
            ProcessStepRow(
                id=f"step-{uuid.uuid4().hex[:8]}",
                engagement_id=engagement_id,
                stream_type=stream_type,
                method_id=mid,
                seq=seq,
                label=name,
            )
        )
    session.flush()
    _persist_generated_bpmn(session, engagement_id, stream_type)


@router.post(
    "/{engagement_id}/{stream_type}/seed-from-baseline",
    response_model=ProcessModelResponse,
)
async def seed_from_baseline(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> ProcessModelResponse:
    """Bootstrap from industry baseline BPMN file. Idempotent replace for stream."""
    require_consultant(actor, "Only consultants may seed the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        engagement = _lock_steps(session, engagement_id)
        stream_cfg = next(
            (
                item
                for item in (engagement.value_streams_config or [])
                if isinstance(item, dict) and item.get("type") == stream_type
            ),
            None,
        )
        if is_custom_stream_type(stream_type) or (
            stream_cfg and stream_cfg.get("origin") == "custom"
        ):
            raise HTTPException(
                status_code=400,
                detail="Custom processes have no baseline template — add steps directly or build the BPMN diagram first.",
            )
        baseline_industry = _resolve_baseline_industry(engagement, stream_type)
        bpmn_path = fuseki.baseline_path(stream_type, baseline_industry).with_suffix(
            ".bpmn"
        )
        if not bpmn_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Baseline BPMN not found for {baseline_industry}/{stream_type}",
            )
        tasks = extract_baseline_task_units(bpmn_path.read_text(encoding="utf-8"))
        _seed_from_tasks(session, engagement_id, stream_type, tasks)
        session.commit()

    return await _build_response(engagement_id, stream_type, _write)


@router.post(
    "/{engagement_id}/{stream_type}/seed-from-process",
    response_model=ProcessModelResponse,
)
async def seed_from_process(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> ProcessModelResponse:
    """Re-seed steps from the engagement's stored process BPMN (file of record)."""
    require_consultant(actor, "Only consultants may seed the process model")
    validate_stream_or_custom(stream_type)

    def _write(session: Session) -> None:
        _lock_steps(session, engagement_id)
        state = session.get(ProcessStateRow, (engagement_id, stream_type))
        if not state or not state.bpmn_xml:
            raise HTTPException(
                status_code=404,
                detail="No process BPMN stored for this stream — load a baseline first",
            )
        tasks = extract_baseline_task_units(state.bpmn_xml)
        if not tasks:
            raise HTTPException(
                status_code=400,
                detail="Stored BPMN has no tasks to import into Steps",
            )
        _seed_from_tasks(session, engagement_id, stream_type, tasks)
        session.commit()

    return await _build_response(engagement_id, stream_type, _write)
