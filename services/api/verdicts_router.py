"""The client's own purpose, which verdicts are given against (PB-109).

Every member reads it. Consultants write it, and it can be rewritten but not
emptied, because verdicts rest on it.
"""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col

from audit import Actor, ActorDep, record_audit
from db import get_session, now_iso
from db_models import ClientPurposeRow
from inventory_store import Sentence
from membership import gate_engagement_access
from org_themes import EMPTY_ORG, OrgThemeId
from scope import ConsultantDep

router = APIRouter(
    prefix="/api/v1/verdicts",
    tags=["verdicts"],
    dependencies=[Depends(gate_engagement_access)],
)

LINES = 20  # the most sentences for one business value


class _Camel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


class PurposeWrite(_Camel):
    statement: Sentence
    ambitions: dict[OrgThemeId, Annotated[list[Sentence], Field(max_length=LINES)]]
    # The `updatedAt` the person opened. None: there was no purpose yet.
    expected_updated_at: str | None = None


class PurposeModel(_Camel):
    statement: str
    ambitions: dict[str, list[str]]
    updated_by: str
    updated_at: str


def _purpose_model(row: ClientPurposeRow) -> PurposeModel:
    return PurposeModel(
        statement=row.statement,
        ambitions={**EMPTY_ORG, **row.ambitions},
        updated_by=row.updated_by_name,
        updated_at=row.updated_at,
    )


def _changed_meanwhile(row: ClientPurposeRow | None) -> HTTPException:
    who = row.updated_by_name if row else "Someone"
    return HTTPException(
        status_code=409,
        detail=f"{who} changed the purpose since you opened it. "
        "Close this, look at it again, and repeat your change.",
    )


def _write(
    session: Session, engagement_id: str, payload: PurposeWrite, actor: Actor
) -> ClientPurposeRow:
    said = {
        "statement": payload.statement,
        "ambitions": {
            theme: lines for theme, lines in payload.ambitions.items() if lines
        },
    }
    stamp = {
        "updated_by_id": actor.id,
        "updated_by_name": actor.name,
        "updated_at": now_iso(),
    }
    # Waits for somebody who is changing it, and reads what they stored.
    row = session.get(ClientPurposeRow, engagement_id, with_for_update=True)
    if (row.updated_at if row else None) != payload.expected_updated_at:
        raise _changed_meanwhile(row)
    if row is None:
        first = session.execute(
            insert(ClientPurposeRow)
            .values(engagement_id=engagement_id, **said, **stamp)
            # Waits for somebody who is writing the first one too.
            .on_conflict_do_nothing()
            .returning(col(ClientPurposeRow.engagement_id))
        ).first()
        row = session.get_one(ClientPurposeRow, engagement_id)
        if first is None:
            raise _changed_meanwhile(row)
        changed = list(said)
    else:
        changed = [field for field in said if said[field] != getattr(row, field)]
        if not changed:
            return row
        for field, value in {**said, **stamp}.items():
            setattr(row, field, value)
    record_audit(
        session,
        actor,
        action="purpose.edited",
        artefact_type="purpose",
        artefact_id=engagement_id,
        engagement_id=engagement_id,
        # Which fields, not their text: the trail outlives the engagement.
        detail={"fields": changed},
    )
    session.commit()
    return row


@router.get("/{engagement_id}/purpose", response_model=PurposeModel | None)
async def get_purpose(
    engagement_id: str, actor: Actor = ActorDep
) -> PurposeModel | None:
    """None when nobody has written it yet."""
    del actor  # auth gate only

    def _run() -> PurposeModel | None:
        with get_session() as session:
            row = session.get(ClientPurposeRow, engagement_id)
            return _purpose_model(row) if row else None

    return await asyncio.to_thread(_run)


@router.put("/{engagement_id}/purpose", response_model=PurposeModel)
async def put_purpose(
    engagement_id: str, payload: PurposeWrite, actor: Actor = ConsultantDep
) -> PurposeModel:
    def _run() -> PurposeModel:
        with get_session() as session:
            return _purpose_model(_write(session, engagement_id, payload, actor))

    return await asyncio.to_thread(_run)
