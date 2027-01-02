"""The applications a client runs, and the platforms they run on (PB-108).

Every member reads both lists. Consultants change them. A stakeholder adds an
application only while tagging a step they may edit (`process_router`).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any, Literal, TypeVar

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from audit import Actor, ActorDep
from db import get_session, now_iso
from db_models import ApplicationRow, InventoryEntry, PlatformRow
from engagements_router import _get_or_404, _resolve_enterprise_functions
from inventory_store import (
    Entry,
    Name,
    OneLine,
    add_entry,
    application_uses,
    entries,
    name_taken,
    platform_ids,
    platform_uses,
    record,
    suggestions,
)
from membership import gate_engagement_access
from profiles import load_profile
from scope import ConsultantDep

router = APIRouter(
    prefix="/api/v1/inventory",
    tags=["inventory"],
    dependencies=[Depends(gate_engagement_access)],
)

_EARLIEST = date(1950, 1, 1)  # before any business software: a typing mistake


def _past_date(value: date) -> date:
    # It can be tomorrow where the person is, and not yet here.
    latest = datetime.now(timezone.utc).date() + timedelta(days=1)
    if not _EARLIEST <= value <= latest:
        raise ValueError(f"must be from {_EARLIEST.year} up to today")
    return value


class _Camel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        from_attributes=True,
    )


class NewPlatform(_Camel):
    name: Name
    owner_function: str | None = None
    owner_contact: OneLine | None = None
    origin: Literal["bought", "built"] | None = None
    in_use_since: Annotated[date, AfterValidator(_past_date)] | None = None
    in_use_since_approximate: bool = False


class NewApplication(NewPlatform):
    platform_ids: list[str] = Field(default_factory=list)


class PlatformEdit(NewPlatform):
    """Only the fields that were sent change."""

    name: Name = Field(default="")
    expected_updated_at: str


class ApplicationEdit(PlatformEdit, NewApplication):
    pass


class PlatformModel(_Camel):
    id: str
    name: str
    owner_function: str | None
    owner_contact: str | None
    origin: str | None
    in_use_since: date | None
    in_use_since_approximate: bool
    updated_at: str


class ApplicationModel(PlatformModel):
    platform_ids: list[str]


Reply = TypeVar("Reply", bound=PlatformModel)


class SuggestionModel(_Camel):
    id: str
    name: str
    category: str


class InventoryModel(_Camel):
    applications: list[ApplicationModel]
    platforms: list[PlatformModel]
    suggestions: list[SuggestionModel]


def _checked(
    session: Session, engagement_id: str, facts: dict[str, Any], sent: set[str]
) -> dict[str, Any]:
    """The facts as they would be stored, or the reason they are refused."""
    if facts["in_use_since_approximate"] and facts["in_use_since"] is None:
        raise HTTPException(
            status_code=422, detail="Give a date, or do not mark it as approximate."
        )
    owner = facts["owner_function"]
    if owner is not None and "owner_function" in sent:
        # Locked, so the function cannot leave the directory meanwhile.
        row = _get_or_404(session, engagement_id, lock=True)
        directory = _resolve_enterprise_functions(row, load_profile(row.industry), {})
        if owner not in {fn.id for fn in directory}:
            raise HTTPException(
                status_code=422,
                detail="The owning function is not in this engagement's directory.",
            )
    checked = {**facts, "owner_contact": facts["owner_contact"] or None}
    if "platform_ids" in sent:
        checked["platform_ids"] = platform_ids(
            session, engagement_id, facts["platform_ids"]
        )
    return checked


def _locked(
    session: Session,
    kind: type[Entry],
    engagement_id: str,
    entry_id: str,
    lock: bool | dict = True,
) -> Entry:
    row = session.get(kind, (engagement_id, entry_id), with_for_update=lock)
    if row is None:
        raise HTTPException(
            status_code=404, detail=f"This {kind.noun} was already removed."
        )
    return row


def _create(
    kind: type[InventoryEntry],
    reply: type[Reply],
    engagement_id: str,
    payload: NewPlatform,
    actor: Actor,
) -> Reply:
    with get_session() as session:
        facts = _checked(
            session, engagement_id, payload.model_dump(), payload.model_fields_set
        )
        entry_id = add_entry(session, kind, engagement_id, actor, facts)
        session.commit()
        return reply.model_validate(session.get_one(kind, (engagement_id, entry_id)))


def _edit(
    kind: type[InventoryEntry],
    reply: type[Reply],
    engagement_id: str,
    entry_id: str,
    payload: PlatformEdit,
    actor: Actor,
) -> Reply:
    stamp = {"expected_updated_at"}
    sent = payload.model_dump(exclude_unset=True, exclude=stamp)
    with get_session() as session:
        if sent.get("owner_function"):
            # The directory is locked before the entry, as when adding.
            _get_or_404(session, engagement_id, lock=True)
        # The key does not change, so whoever names it need not wait for a rename.
        row = _locked(session, kind, engagement_id, entry_id, {"key_share": True})
        if row.updated_at != payload.expected_updated_at:
            raise HTTPException(
                status_code=409,
                detail=f"Someone changed this {kind.noun} since you opened it. "
                "Close this, look at it again, and repeat your change.",
            )
        before = {
            field: getattr(row, field)
            for field in type(payload).model_fields
            if field not in stamp
        }
        facts = _checked(session, engagement_id, {**before, **sent}, set(sent))
        changed = [field for field in before if facts[field] != before[field]]
        if not changed:
            return reply.model_validate(row)
        for field in changed:
            setattr(row, field, facts[field])
        row.updated_at = now_iso()
        try:
            session.flush()
        except IntegrityError as error:
            session.rollback()
            raise name_taken(session, kind, engagement_id, facts["name"]) from error
        detail: dict[str, Any] = {"name": row.name}
        if "name" in changed:
            detail["previousName"] = before["name"]
        # Which facts, not their values: the contact can be a person's name.
        detail["fields"] = [to_camel(field) for field in changed]
        record(session, kind, engagement_id, actor, "edited", entry_id, detail)
        session.commit()
        return reply.model_validate(row)


def _remove(
    kind: type[InventoryEntry],
    uses: Callable[[Session, str, str], list[str]],
    engagement_id: str,
    entry_id: str,
    actor: Actor,
) -> None:
    with get_session() as session:
        row = _locked(session, kind, engagement_id, entry_id)
        used = uses(session, engagement_id, entry_id)
        if used:
            raise HTTPException(
                status_code=409, detail=f"“{row.name}” is in use. {' '.join(used)}"
            )
        session.delete(row)
        detail = {"name": row.name}
        record(session, kind, engagement_id, actor, "removed", entry_id, detail)
        session.commit()


@router.get("/{engagement_id}", response_model=InventoryModel)
async def get_inventory(engagement_id: str, actor: Actor = ActorDep) -> InventoryModel:
    del actor  # auth gate only

    def _run() -> InventoryModel:
        with get_session() as session:
            owned = entries(session, ApplicationRow, engagement_id)
            platforms = entries(session, PlatformRow, engagement_id)
            return InventoryModel(
                applications=[ApplicationModel.model_validate(row) for row in owned],
                platforms=[PlatformModel.model_validate(row) for row in platforms],
                suggestions=[
                    SuggestionModel.model_validate(vendor)
                    for vendor in suggestions(owned)
                ],
            )

    return await asyncio.to_thread(_run)


@router.post("/{engagement_id}/applications", response_model=ApplicationModel)
async def create_application(
    engagement_id: str, payload: NewApplication, actor: Actor = ConsultantDep
) -> ApplicationModel:
    return await asyncio.to_thread(
        _create, ApplicationRow, ApplicationModel, engagement_id, payload, actor
    )


# `:path`, because an application made from an old step tag has that tag as its
# id, and a tag could be any text.
@router.patch(
    "/{engagement_id}/applications/{app_id:path}", response_model=ApplicationModel
)
async def edit_application(
    engagement_id: str,
    app_id: str,
    payload: ApplicationEdit,
    actor: Actor = ConsultantDep,
) -> ApplicationModel:
    return await asyncio.to_thread(
        _edit, ApplicationRow, ApplicationModel, engagement_id, app_id, payload, actor
    )


@router.delete("/{engagement_id}/applications/{app_id:path}", status_code=204)
async def remove_application(
    engagement_id: str, app_id: str, actor: Actor = ConsultantDep
) -> None:
    await asyncio.to_thread(
        _remove, ApplicationRow, application_uses, engagement_id, app_id, actor
    )


@router.post("/{engagement_id}/platforms", response_model=PlatformModel)
async def create_platform(
    engagement_id: str, payload: NewPlatform, actor: Actor = ConsultantDep
) -> PlatformModel:
    return await asyncio.to_thread(
        _create, PlatformRow, PlatformModel, engagement_id, payload, actor
    )


@router.patch("/{engagement_id}/platforms/{platform_id}", response_model=PlatformModel)
async def edit_platform(
    engagement_id: str,
    platform_id: str,
    payload: PlatformEdit,
    actor: Actor = ConsultantDep,
) -> PlatformModel:
    return await asyncio.to_thread(
        _edit, PlatformRow, PlatformModel, engagement_id, platform_id, payload, actor
    )


@router.delete("/{engagement_id}/platforms/{platform_id}", status_code=204)
async def remove_platform(
    engagement_id: str, platform_id: str, actor: Actor = ConsultantDep
) -> None:
    await asyncio.to_thread(
        _remove, PlatformRow, platform_uses, engagement_id, platform_id, actor
    )
