"""Teleology matrix persistence (Postgres). JSON matches the web app's
TeleologyRow/TeleologyMatrix types. Stream-level rows are auto-created for
every loaded value stream when the matrix is fetched.

Step 4 (Target State / PB-090): `objectives` is the measurable source of
truth; `goals` is the projected statement list for downstream consumers.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from audit import Actor, ActorDep, record_audit
from db import get_session
from db_models import EngagementRow, TeleologyRowDB, ValueStreamRow
from fastapi import APIRouter, Depends, HTTPException

from membership import gate_engagement_access
from org_themes import EMPTY_ORG, ORG_THEMES
from profiles import FUNCTION_UNIT_LIBRARY
from pydantic import BaseModel, ConfigDict, Field
from scope import require_edit_unit
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, select
from stream_ids import validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/teleology",
    tags=["teleology"],
    dependencies=[Depends(gate_engagement_access)],
)

VALID_STATUSES = {"draft", "in_review", "approved", "rejected"}


def _now() -> str:
    return datetime.now(UTC).isoformat()


class TeleologyObjectiveModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    statement: str
    kpi: str | None = None
    current_value: str | None = Field(default=None, alias="currentValue")
    target_value: str | None = Field(default=None, alias="targetValue")
    horizon: str | None = None
    owner_function_id: str | None = Field(default=None, alias="ownerFunctionId")


class TeleologyRowModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    function_unit: str | None = Field(default=None, alias="functionUnit")
    goals: list[str]
    gaps: list[str]
    ambitions: list[str]
    org_ambitions: dict = Field(alias="orgAmbitions")
    objectives: list[TeleologyObjectiveModel] = Field(default_factory=list)
    approval_status: str = Field(alias="approvalStatus")
    updated_at: str = Field(alias="updatedAt")


class TeleologyMatrixModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    rows: list[TeleologyRowModel]


class UpdateRowRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    goals: list[str] | None = None
    gaps: list[str] | None = None
    ambitions: list[str] | None = None
    org_ambitions: dict | None = Field(default=None, alias="orgAmbitions")
    objectives: list[TeleologyObjectiveModel] | None = None


class AddFunctionRowRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    stream_type: str = Field(alias="streamType")
    function_unit: str = Field(alias="functionUnit")


class StatusRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    approval_status: str = Field(alias="approvalStatus")


def _normalize_objectives(
    items: list[TeleologyObjectiveModel] | list[dict] | None,
) -> list[dict]:
    if not items:
        return []
    normalized: list[dict] = []
    for item in items:
        data = (
            item.model_dump(by_alias=True)
            if isinstance(item, TeleologyObjectiveModel)
            else dict(item)
        )
        statement = str(data.get("statement") or "").strip()
        if not statement:
            continue
        obj_id = str(data.get("id") or "").strip() or f"obj-{uuid.uuid4().hex[:8]}"
        normalized.append(
            {
                "id": obj_id,
                "statement": statement,
                "kpi": (str(data["kpi"]).strip() if data.get("kpi") else None) or None,
                "currentValue": (
                    str(data["currentValue"]).strip()
                    if data.get("currentValue")
                    else None
                )
                or None,
                "targetValue": (
                    str(data["targetValue"]).strip()
                    if data.get("targetValue")
                    else None
                )
                or None,
                "horizon": (
                    str(data["horizon"]).strip() if data.get("horizon") else None
                )
                or None,
                "ownerFunctionId": (
                    str(data["ownerFunctionId"]).strip()
                    if data.get("ownerFunctionId")
                    else None
                )
                or None,
            }
        )
    return normalized


def _objectives_from_goals(goals: list[str] | None) -> list[dict]:
    return [
        {
            "id": f"syn-{idx}",
            "statement": statement,
            "kpi": None,
            "currentValue": None,
            "targetValue": None,
            "horizon": None,
            "ownerFunctionId": None,
        }
        for idx, statement in enumerate(goals or [])
        if isinstance(statement, str) and statement.strip()
    ]


def _beside(stated: list[str] | None, drafted: list[str] | None) -> list[str]:
    """What is stated, unchanged, then each drafted text it does not hold yet."""
    items = list(stated or [])
    held = {"", *(str(text).strip().casefold() for text in items)}
    for text in drafted or []:
        key = text.strip().casefold() if isinstance(text, str) else ""
        if key not in held:
            held.add(key)
            items.append(text.strip())
    return items


def add_draft(row: TeleologyRowDB, drafted: dict) -> None:
    """Put an agent's drafted row beside what the row holds (PB-143, PB-146).

    Nothing already on the row is changed or removed, and the same draft twice
    adds nothing. A drafted goal becomes an objective with a statement only: the
    consultant adds the measure.
    """
    objectives = list(row.objectives or []) or _objectives_from_goals(row.goals)
    stated = [str(item.get("statement")) for item in objectives]
    added = _beside(stated, drafted.get("goals"))[len(stated) :]
    row.objectives = _normalize_objectives(
        objectives + [{"statement": goal} for goal in added]
    )
    row.goals = [item["statement"] for item in row.objectives]
    row.gaps = _beside(row.gaps, drafted.get("gaps"))
    row.ambitions = _beside(row.ambitions, drafted.get("ambitions"))
    themes = {**EMPTY_ORG, **(row.org_ambitions or {})}
    ambitions = drafted.get("orgAmbitions") or {}
    for theme in ORG_THEMES:
        themes[theme] = _beside(themes[theme], ambitions.get(theme))
    row.org_ambitions = themes


def _to_model(row: TeleologyRowDB) -> TeleologyRowModel:
    stored = list(row.objectives or [])
    objectives = stored if stored else _objectives_from_goals(row.goals)
    return TeleologyRowModel(
        id=row.id,
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        function_unit=row.function_unit,
        goals=row.goals or [],
        gaps=row.gaps or [],
        ambitions=row.ambitions or [],
        org_ambitions={**EMPTY_ORG, **(row.org_ambitions or {})},
        objectives=[
            TeleologyObjectiveModel.model_validate(item) for item in objectives
        ],
        approval_status=row.approval_status,
        updated_at=row.updated_at,
    )


def _loaded_stream_types(session, engagement_id: str) -> list[str]:
    streams = session.exec(
        select(ValueStreamRow).where(
            ValueStreamRow.engagement_id == engagement_id,
            ValueStreamRow.baseline_loaded.is_(True),
        )
    ).all()
    return [stream.type for stream in streams]


def allowed_function_units(session, engagement_id: str) -> set[str]:
    allowed = set(FUNCTION_UNIT_LIBRARY)
    engagement = session.get(EngagementRow, engagement_id)
    if engagement and isinstance(engagement.enterprise_functions, list):
        for entry in engagement.enterprise_functions:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                allowed.add(entry["id"])
    return allowed


def _get_row_or_404(session, engagement_id: str, row_id: str) -> TeleologyRowDB:
    row = session.get(TeleologyRowDB, row_id)
    if not row or row.engagement_id != engagement_id:
        raise HTTPException(status_code=404, detail="Teleology row not found")
    return row


def blank_row(
    engagement_id: str, stream_type: str, function_unit: str | None
) -> TeleologyRowDB:
    """The empty row for a process, or for one function in it, under its fixed id."""
    return TeleologyRowDB(
        id=f"tel-{stream_type}-{function_unit or 'stream'}-{engagement_id[-8:]}",
        engagement_id=engagement_id,
        stream_type=stream_type,
        function_unit=function_unit,
        goals=[],
        gaps=[],
        ambitions=[],
        org_ambitions=dict(EMPTY_ORG),
        objectives=[],
        approval_status="draft",
        updated_at=_now(),
    )


def insert_missing(session: Session, rows: list[TeleologyRowDB]) -> set[str]:
    """Store the rows nobody has stored yet; return the ids of those.

    Somebody else may be inserting the same row. This waits for them and skips it
    (PB-164), so read the rows afterwards. One order for everyone: two calls
    cannot deadlock.
    """
    if not rows:
        return set()
    return set(
        session.execute(
            insert(TeleologyRowDB)
            .values([row.model_dump() for row in sorted(rows, key=lambda r: r.id)])
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(TeleologyRowDB.id)
        ).scalars()
    )


@router.get("/{engagement_id}", response_model=TeleologyMatrixModel)
def get_matrix(engagement_id: str, actor: Actor = ActorDep) -> TeleologyMatrixModel:
    with get_session() as session:
        loaded = _loaded_stream_types(session, engagement_id)

        in_engagement = select(TeleologyRowDB).where(
            TeleologyRowDB.engagement_id == engagement_id
        )
        rows = session.exec(in_engagement).all()

        # Auto-create the stream-level row for loaded streams that lack one
        existing_stream_rows = {
            row.stream_type for row in rows if row.function_unit is None
        }
        missing = [
            blank_row(engagement_id, stream_type, None)
            for stream_type in set(loaded) - existing_stream_rows
        ]
        if missing:
            insert_missing(session, missing)
            session.commit()
            rows = session.exec(in_engagement).all()

        visible = [row for row in rows if row.stream_type in set(loaded)]
        visible.sort(
            key=lambda r: (
                r.stream_type,
                r.function_unit is not None,
                r.function_unit or "",
            )
        )
        return TeleologyMatrixModel(
            engagement_id=engagement_id,
            rows=[_to_model(row) for row in visible],
        )


@router.patch("/{engagement_id}/rows/{row_id}", response_model=TeleologyRowModel)
def update_row(
    engagement_id: str,
    row_id: str,
    payload: UpdateRowRequest,
    actor: Actor = ActorDep,
) -> TeleologyRowModel:
    with get_session() as session:
        row = _get_row_or_404(session, engagement_id, row_id)
        require_edit_unit(actor, row.function_unit)
        if payload.objectives is not None:
            normalized = _normalize_objectives(payload.objectives)
            row.objectives = normalized
            row.goals = [item["statement"] for item in normalized]
        elif payload.goals is not None:
            row.goals = payload.goals
        if payload.gaps is not None:
            row.gaps = payload.gaps
        if payload.ambitions is not None:
            row.ambitions = payload.ambitions
        if payload.org_ambitions is not None:
            row.org_ambitions = {
                **EMPTY_ORG,
                **(row.org_ambitions or {}),
                **payload.org_ambitions,
            }
        row.updated_at = _now()
        session.add(row)
        record_audit(
            session,
            actor,
            action="teleology.row_updated",
            artefact_type="teleology_row",
            artefact_id=row_id,
            engagement_id=engagement_id,
            detail={
                "streamType": row.stream_type,
                "functionUnit": row.function_unit,
                "fields": sorted(payload.model_dump(exclude_unset=True).keys()),
            },
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)


@router.post("/{engagement_id}/rows", response_model=TeleologyRowModel)
def add_function_row(
    engagement_id: str,
    payload: AddFunctionRowRequest,
    actor: Actor = ActorDep,
) -> TeleologyRowModel:
    validate_stream_or_custom(payload.stream_type)
    require_edit_unit(actor, payload.function_unit)
    with get_session() as session:
        allowed = allowed_function_units(session, engagement_id)
        if payload.function_unit not in allowed:
            raise HTTPException(
                status_code=400,
                detail=(
                    "functionUnit must be a standard unit or a custom "
                    "Enterprise Function declared on this engagement"
                ),
            )
        existing = session.exec(
            select(TeleologyRowDB).where(
                TeleologyRowDB.engagement_id == engagement_id,
                TeleologyRowDB.stream_type == payload.stream_type,
                TeleologyRowDB.function_unit == payload.function_unit,
            )
        ).first()
        if existing:
            return _to_model(existing)

        blank = blank_row(engagement_id, payload.stream_type, payload.function_unit)
        if insert_missing(session, [blank]):
            record_audit(
                session,
                actor,
                action="teleology.row_added",
                artefact_type="teleology_row",
                artefact_id=blank.id,
                engagement_id=engagement_id,
                detail={
                    "streamType": payload.stream_type,
                    "functionUnit": payload.function_unit,
                },
            )
        session.commit()
        return _to_model(session.get_one(TeleologyRowDB, blank.id))


@router.post("/{engagement_id}/rows/{row_id}/status", response_model=TeleologyRowModel)
def set_status(
    engagement_id: str,
    row_id: str,
    payload: StatusRequest,
    actor: Actor = ActorDep,
) -> TeleologyRowModel:
    if payload.approval_status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid approval status")
    with get_session() as session:
        row = _get_row_or_404(session, engagement_id, row_id)
        require_edit_unit(actor, row.function_unit)
        previous = row.approval_status
        row.approval_status = payload.approval_status
        row.updated_at = _now()
        session.add(row)
        record_audit(
            session,
            actor,
            action="teleology.status_changed",
            artefact_type="teleology_row",
            artefact_id=row_id,
            engagement_id=engagement_id,
            detail={
                "streamType": row.stream_type,
                "functionUnit": row.function_unit,
                "from": previous,
                "to": payload.approval_status,
            },
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)
