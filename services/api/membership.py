"""Engagement membership. The participant record is the allow list.

A route with no engagement id is left alone. A route with one id is 404
when this actor's userId is not on that engagement. Two different ids on
the same request are 400. Missing and foreign engagements use the same
404 so a guessed id is not confirmed.
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextvars import ContextVar
from dataclasses import replace
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    from audit import Actor

logger = logging.getLogger(__name__)

# None: the gate has not run. []: this request grants no function units.
participant_scope: ContextVar[list[str] | None] = ContextVar(
    "ots_participant_scope", default=None
)
# None: no engagement was named, or its record holds no role.
participant_role: ContextVar[str | None] = ContextVar(
    "ots_participant_role", default=None
)


def member_ids(participants: object) -> set[str]:
    """userId values on the participant record. Blank ids do not count."""
    if not isinstance(participants, list):
        return set()
    found: set[str] = set()
    for item in participants:
        if not isinstance(item, dict):
            continue
        user_id = item.get("userId")
        if isinstance(user_id, str) and user_id.strip():
            found.add(user_id)
    return found


def participant_record(participants: object, user_id: str) -> dict:
    """This user's participant. {} when there is none."""
    if not isinstance(participants, list):
        return {}
    for item in participants:
        if isinstance(item, dict) and item.get("userId") == user_id:
            return item
    return {}


def record_function_units(record: dict) -> list[str]:
    """functionUnits on one participant. Missing means no units."""
    raw = record.get("functionUnits")
    if not isinstance(raw, list):
        return []
    return [unit.strip() for unit in raw if isinstance(unit, str) and unit.strip()]


def engagement_role(signed_in: str, recorded: str | None) -> str:
    """The lower of the two roles (PB-139). The record never raises anyone.

    A record without a role limits nothing. No write leaves one out.
    """
    if signed_in == "consultant" and recorded == "stakeholder":
        return "stakeholder"
    return signed_in


def require_member_engagement(session, engagement_id: str, actor: Actor) -> Actor:
    """This actor as they are on that engagement, for a route that names a child.

    404 when the engagement is missing or this actor is not a participant.
    """
    from db_models import EngagementRow

    row = session.get(EngagementRow, engagement_id)
    if row is None or actor.id not in member_ids(row.participants):
        raise HTTPException(status_code=404, detail="Engagement not found")
    record = participant_record(row.participants, actor.id)
    return replace(
        actor,
        role=engagement_role(actor.role, record.get("role")),
        function_units=record_function_units(record),
    )


def assert_member(engagement_id: str, actor: Actor) -> dict:
    """404 unless this actor is a participant. Returns that participant."""
    from db import get_session
    from db_models import EngagementRow

    with get_session() as session:
        row = session.get(EngagementRow, engagement_id)
        if row is None or actor.id not in member_ids(row.participants):
            raise HTTPException(status_code=404, detail="Engagement not found")
        return participant_record(row.participants, actor.id)


def _upsert_person(actor: Actor) -> None:
    from db import get_session, now_iso
    from db_models import PersonRow
    from sqlalchemy import or_
    from sqlalchemy.dialects.postgresql import insert

    seen = {
        "name": actor.name,
        "username": actor.username,
        "role": actor.role,
        "verified": actor.verified,
        "last_seen_at": now_iso(),
    }
    people = PersonRow.__table__
    with get_session() as session:
        session.execute(
            insert(people)
            .values(id=actor.id, **seen)
            .on_conflict_do_update(
                index_elements=[people.c.id],
                set_=seen,
                # Demo headers may not rewrite somebody a token proved.
                where=or_(actor.verified, people.c.verified.is_(False)),
            )
        )
        session.commit()


def record_sign_in(actor: Actor) -> None:
    """Remember who signed in, so a consultant can pick them (PB-139)."""
    try:
        _upsert_person(actor)
    except Exception:
        logger.warning("sign-in was not recorded", exc_info=True)


def actor_from_request(request: Request) -> Actor:
    from audit import build_actor

    return build_actor(
        authorization=request.headers.get("authorization"),
        user_id=request.headers.get("x-ots-user-id"),
        user_name=request.headers.get("x-ots-user-name"),
        user_role=request.headers.get("x-ots-user-role"),
        function_units_header=request.headers.get("x-ots-function-units"),
    )


async def engagement_ids_from_request(request: Request) -> set[str]:
    """Ids the request names. Path, query, and JSON body must agree."""
    found: set[str] = set()
    path_id = request.path_params.get("engagement_id")
    if isinstance(path_id, str) and path_id.strip():
        found.add(path_id.strip())
    query_id = request.query_params.get("engagementId")
    if isinstance(query_id, str) and query_id.strip():
        found.add(query_id.strip())
    if request.method not in {"POST", "PUT", "PATCH"}:
        return found
    content_type = request.headers.get("content-type", "")
    if "application/json" not in content_type:
        return found
    raw = await request.body()
    if not raw:
        return found
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return found
    if not isinstance(payload, dict):
        return found
    body_id = payload.get("engagementId")
    if body_id is None:
        body_id = payload.get("engagement_id")
    if isinstance(body_id, str) and body_id.strip():
        found.add(body_id.strip())
    return found


async def gate_engagement_access(request: Request) -> None:
    """Router dependency. Skips routes that do not name an engagement."""
    ids = await engagement_ids_from_request(request)
    if not ids:
        participant_scope.set([])
        participant_role.set(None)
        return
    if len(ids) > 1:
        raise HTTPException(status_code=400, detail="Engagement id mismatch")
    actor = actor_from_request(request)
    engagement_id = next(iter(ids))
    record = await asyncio.to_thread(assert_member, engagement_id, actor)
    participant_scope.set(record_function_units(record))
    participant_role.set(record.get("role"))
