"""Solution options + initiative candidates: read + lifecycle endpoints.

The rows are drafted by the agents in agents_router (bridge-gaps,
draft-initiatives); a consultant can also write an initiative by hand and edit a
draft one (PB-110). Consultants accept or dismiss here. Accepting a solution
option with a draft teleology row attached appends the option title to that
row's ambitions — a visible draft materialization that never touches
in_review/approved rows.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException

from membership import gate_engagement_access
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlmodel import select

from audit import Actor, ActorDep, record_audit
from db import get_session, now_iso
from db_models import (
    EngagementRow,
    InitiativeRow,
    SolutionOptionRow,
    TeleologyRowDB,
    ValueStreamRow,
)
from initiative_draft import normalize_initiative_item
from inventory_store import REMOVED, Note, named_ids, names
from scope import require_consultant, require_edit_unit
from stream_ids import is_custom_stream_type
from stream_scope import stream_is_enabled
from teleology_router import allowed_function_units

router = APIRouter(
    prefix="/api/v1/solutions",
    tags=["solutions"],
    dependencies=[Depends(gate_engagement_access)],
)

OPTION_STATUSES = {"draft", "accepted", "dismissed"}


class ProposedChangeModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    kind: str  # add_step | modify_step | tag_system | add_class | link_class_goal | update_teleology | other
    description: str
    target_id: str | None = Field(default=None, alias="targetId")
    target_label: str | None = Field(default=None, alias="targetLabel")


class SolutionOptionModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    function_unit: str | None = Field(default=None, alias="functionUnit")
    teleology_row_id: str | None = Field(default=None, alias="teleologyRowId")
    title: str
    option_type: str = Field(alias="optionType")
    rationale: str
    proposed_changes: list[ProposedChangeModel] = Field(alias="proposedChanges")
    impacted_steps: list[dict] = Field(alias="impactedSteps")
    impacted_classes: list[dict] = Field(alias="impactedClasses")
    effort: str
    impact: str
    status: str
    source: str
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class InitiativeStreamLinkModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    stream_type: str = Field(alias="streamType")
    role: str
    step_names: list[str] = Field(default_factory=list, alias="stepNames")
    class_labels: list[str] = Field(default_factory=list, alias="classLabels")


class NamedApplication(BaseModel):
    """What an initiative does to one of the client's applications (PB-108)."""

    model_config = ConfigDict(populate_by_name=True)

    application_id: str = Field(alias="applicationId")
    effect: Literal["replaces", "changes"]
    note: Note = ""  # which features, when it is not all of it


class InitiativeApplicationModel(NamedApplication):
    name: str  # the one it has now


class InitiativeModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    name: str
    narrative: str
    streams: list[str]
    function_units: list[str] = Field(alias="functionUnits")
    stream_links: list[InitiativeStreamLinkModel] = Field(alias="streamLinks")
    consolidates: list[str]
    org_impact: dict = Field(alias="orgImpact")
    applications: list[InitiativeApplicationModel]
    horizon: str
    status: str
    source: str
    edited_by_person: bool = Field(alias="editedByPerson")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


Horizon = Literal["now", "next", "later"]
OrgThemeId = Literal["revenue", "cost", "cx", "ttm"]
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CreateInitiativeRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: RequiredText
    streams: list[str]  # none at all is refused in _write_content
    narrative: str = ""
    horizon: Horizon = "next"
    function_units: list[str] = Field(default_factory=list, alias="functionUnits")
    consolidates: list[str] = Field(default_factory=list)
    org_impact: dict[OrgThemeId, str] = Field(default_factory=dict, alias="orgImpact")
    applications: list[NamedApplication] = Field(default_factory=list)


class EditInitiativeRequest(CreateInitiativeRequest):
    """The same fields, all optional: one that is not sent stays as it is."""

    # The `updatedAt` the client opened. Required: no client predates it.
    expected_updated_at: str = Field(alias="expectedUpdatedAt")
    name: RequiredText = ""
    streams: list[str] = Field(default_factory=list)


class StatusRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: str


def option_to_model(row: SolutionOptionRow) -> SolutionOptionModel:
    return SolutionOptionModel(
        id=row.id,
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        function_unit=row.function_unit,
        teleology_row_id=row.teleology_row_id,
        title=row.title,
        option_type=row.option_type,
        rationale=row.rationale or "",
        proposed_changes=[ProposedChangeModel(**c) for c in row.proposed_changes or []],
        impacted_steps=row.impacted_steps or [],
        impacted_classes=row.impacted_classes or [],
        effort=row.effort,
        impact=row.impact,
        status=row.status,
        source=row.source,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def initiative_to_model(row: InitiativeRow, called: dict[str, str]) -> InitiativeModel:
    """`called` is the engagement's applications by id: `inventory_store.names`."""
    return InitiativeModel(
        id=row.id,
        engagement_id=row.engagement_id,
        name=row.name,
        narrative=row.narrative or "",
        streams=row.streams or [],
        function_units=row.function_units or [],
        stream_links=[
            InitiativeStreamLinkModel(**link) for link in row.stream_links or []
        ],
        consolidates=row.consolidates or [],
        org_impact=row.org_impact or {},
        applications=[
            InitiativeApplicationModel(
                **item, name=called.get(item["applicationId"], REMOVED)
            )
            for item in row.applications
        ],
        horizon=row.horizon,
        status=row.status,
        source=row.source,
        edited_by_person=row.edited_by_person,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/{engagement_id}/options", response_model=list[SolutionOptionModel])
def list_options(
    engagement_id: str,
    stream_type: str | None = None,
    actor: Actor = ActorDep,
) -> list[SolutionOptionModel]:
    with get_session() as session:
        statement = select(SolutionOptionRow).where(
            SolutionOptionRow.engagement_id == engagement_id
        )
        if stream_type:
            statement = statement.where(SolutionOptionRow.stream_type == stream_type)
        rows = session.exec(statement).all()
        rows.sort(key=lambda r: (r.status != "draft", r.stream_type, r.created_at))
        return [option_to_model(row) for row in rows]


@router.post(
    "/{engagement_id}/options/{option_id}/status",
    response_model=SolutionOptionModel,
)
def set_option_status(
    engagement_id: str,
    option_id: str,
    payload: StatusRequest,
    actor: Actor = ActorDep,
) -> SolutionOptionModel:
    if payload.status not in OPTION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")
    require_consultant(actor, "Only consultants may accept or dismiss solution options")
    with get_session() as session:
        row = session.get(SolutionOptionRow, option_id)
        if not row or row.engagement_id != engagement_id:
            raise HTTPException(status_code=404, detail="Solution option not found")
        previous = row.status
        row.status = payload.status
        row.updated_at = now_iso()
        session.add(row)

        materialized = False
        if payload.status == "accepted" and row.teleology_row_id:
            teleology = session.get(TeleologyRowDB, row.teleology_row_id)
            if (
                teleology
                and teleology.engagement_id == engagement_id
                and teleology.approval_status == "draft"
            ):
                require_edit_unit(actor, teleology.function_unit)
                ambitions = list(teleology.ambitions or [])
                if row.title not in ambitions:
                    ambitions.append(row.title)
                    teleology.ambitions = ambitions
                    teleology.updated_at = now_iso()
                    session.add(teleology)
                    materialized = True

        record_audit(
            session,
            actor,
            action=f"solution_option.{payload.status}",
            artefact_type="solution_option",
            artefact_id=option_id,
            engagement_id=engagement_id,
            detail={
                "streamType": row.stream_type,
                "from": previous,
                "to": payload.status,
                "materializedToTeleology": materialized,
            },
        )
        session.commit()
        session.refresh(row)
        return option_to_model(row)


@router.get("/{engagement_id}/initiatives", response_model=list[InitiativeModel])
def list_initiatives(
    engagement_id: str, actor: Actor = ActorDep
) -> list[InitiativeModel]:
    with get_session() as session:
        rows = session.exec(
            select(InitiativeRow).where(InitiativeRow.engagement_id == engagement_id)
        ).all()
        rows.sort(key=lambda r: (r.status != "draft", r.created_at))
        called = names(session, engagement_id)
        return [initiative_to_model(row, called) for row in rows]


def usable_streams(session, engagement_id: str) -> set[str]:
    """The processes the Initiatives screen offers: loaded (or the client's own)
    and switched on."""
    engagement = session.get(EngagementRow, engagement_id)
    config = engagement.value_streams_config if engagement else None
    rows = session.exec(
        select(ValueStreamRow).where(ValueStreamRow.engagement_id == engagement_id)
    ).all()
    return {
        row.type
        for row in rows
        if (row.baseline_loaded or is_custom_stream_type(row.type))
        and stream_is_enabled(config, row.type)
    }


# Column on InitiativeRow for each field a person writes.
_WRITTEN_FIELDS = {
    "name": "name",
    "narrative": "narrative",
    "horizon": "horizon",
    "streams": "streams",
    "functionUnits": "function_units",
    "consolidates": "consolidates",
    "orgImpact": "org_impact",
    "applications": "applications",
}


def _write_content(session, row: InitiativeRow, sent: dict, actor: Actor) -> list[str]:
    """Put what a person sent on the row; returns the fields that changed.

    An unknown process or function is refused, not dropped. One the row already
    names stays allowed, so switching a process off does not block an edit.
    """
    streams = usable_streams(session, row.engagement_id) | set(row.streams or [])
    units = allowed_function_units(session, row.engagement_id) | set(
        row.function_units or []
    )
    unknown = [item for item in sent.get("streams", []) if item not in streams]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Not a loaded process of this engagement: {', '.join(unknown)}",
        )
    unknown = [item for item in sent.get("functionUnits", []) if item not in units]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Not a function of this engagement: {', '.join(unknown)}",
        )

    before = {key: getattr(row, column) for key, column in _WRITTEN_FIELDS.items()}
    item = normalize_initiative_item(
        {**before, "streamLinks": row.stream_links, **sent}, streams, min_streams=1
    )
    if item is None:
        raise HTTPException(status_code=422, detail="Name at least one process.")
    if "applications" in sent:
        # Not part of `normalize_initiative_item`: a model's draft goes through
        # that, and only a person says what is replaced (PB-108).
        wanted = [named["applicationId"] for named in sent["applications"]]
        if len(set(wanted)) < len(wanted):
            raise HTTPException(
                status_code=422, detail="Name each application only once."
            )
        named_ids(session, row.engagement_id, actor, wanted, [])
        # An edit holds only what was sent, and a note may not have been.
        item["applications"] = [{"note": "", **named} for named in sent["applications"]]
    changed = [key for key in sent if item[key] != before[key]]
    for key in changed:
        setattr(row, _WRITTEN_FIELDS[key], item[key])
    if "streams" in changed:
        row.stream_links = item["streamLinks"]
    return changed


@router.post("/{engagement_id}/initiatives", response_model=InitiativeModel)
async def create_initiative(
    engagement_id: str, payload: CreateInitiativeRequest, actor: Actor = ActorDep
) -> InitiativeModel:
    require_consultant(actor, "Only consultants may write initiatives")

    def _run() -> InitiativeModel:
        with get_session() as session:
            stamp = now_iso()
            row = InitiativeRow(
                id=f"init-{uuid.uuid4().hex[:12]}",
                engagement_id=engagement_id,
                name="",
                narrative="",
                source="manual",
                edited_by_person=True,
                created_at=stamp,
                updated_at=stamp,
            )
            _write_content(session, row, payload.model_dump(by_alias=True), actor)
            session.add(row)
            record_audit(
                session,
                actor,
                action="initiative.created",
                artefact_type="initiative",
                artefact_id=row.id,
                engagement_id=engagement_id,
                detail={"streams": row.streams},
            )
            session.commit()
            session.refresh(row)
            return initiative_to_model(row, names(session, engagement_id))

    return await asyncio.to_thread(_run)


@router.patch(
    "/{engagement_id}/initiatives/{initiative_id}", response_model=InitiativeModel
)
async def edit_initiative(
    engagement_id: str,
    initiative_id: str,
    payload: EditInitiativeRequest,
    actor: Actor = ActorDep,
) -> InitiativeModel:
    require_consultant(actor, "Only consultants may write initiatives")

    def _run() -> InitiativeModel:
        with get_session() as session:
            # Locked, so the checks below are about the version that is written.
            row = session.get(InitiativeRow, initiative_id, with_for_update=True)
            if not row or row.engagement_id != engagement_id:
                raise HTTPException(status_code=404, detail="Initiative not found")
            if row.status != "draft":
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"This initiative is {row.status}. "
                        "Return it to draft before you edit it."
                    ),
                )
            if payload.expected_updated_at != row.updated_at:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This initiative changed since you opened it. Copy what "
                        "you need, then discard your changes to see the new version."
                    ),
                )
            sent = payload.model_dump(
                by_alias=True, exclude_unset=True, exclude={"expected_updated_at"}
            )
            changed = _write_content(session, row, sent, actor)
            if changed:
                row.edited_by_person = True
                row.updated_at = now_iso()
                session.add(row)
                record_audit(
                    session,
                    actor,
                    action="initiative.edited",
                    artefact_type="initiative",
                    artefact_id=initiative_id,
                    engagement_id=engagement_id,
                    detail={"fields": changed},
                )
                session.commit()
                session.refresh(row)
            return initiative_to_model(row, names(session, engagement_id))

    return await asyncio.to_thread(_run)


@router.post(
    "/{engagement_id}/initiatives/{initiative_id}/status",
    response_model=InitiativeModel,
)
def set_initiative_status(
    engagement_id: str,
    initiative_id: str,
    payload: StatusRequest,
    actor: Actor = ActorDep,
) -> InitiativeModel:
    if payload.status not in OPTION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")
    require_consultant(actor, "Only consultants may accept or dismiss initiatives")
    with get_session() as session:
        row = session.get(InitiativeRow, initiative_id)
        if not row or row.engagement_id != engagement_id:
            raise HTTPException(status_code=404, detail="Initiative not found")
        previous = row.status
        row.status = payload.status
        row.updated_at = now_iso()
        session.add(row)
        record_audit(
            session,
            actor,
            action=f"initiative.{payload.status}",
            artefact_type="initiative",
            artefact_id=initiative_id,
            engagement_id=engagement_id,
            detail={"from": previous, "to": payload.status},
        )
        session.commit()
        session.refresh(row)
        return initiative_to_model(row, names(session, engagement_id))
