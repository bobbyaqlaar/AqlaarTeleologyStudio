"""Engagement membership. The participant record is the allow list.

A route with no engagement id is left alone. A route with one id is 404
when this actor's userId is not on that engagement. Two different ids on
the same request are 400. Missing and foreign engagements use the same
404 so a guessed id is not confirmed.
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    from audit import Actor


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


def require_member_engagement(session, engagement_id: str, actor: Actor) -> None:
    """404 when the engagement is missing or this actor is not a participant."""
    from db_models import EngagementRow

    row = session.get(EngagementRow, engagement_id)
    if row is None or actor.id not in member_ids(row.participants):
        raise HTTPException(status_code=404, detail="Engagement not found")


def assert_member(engagement_id: str, actor: Actor) -> None:
    from db import get_session

    with get_session() as session:
        require_member_engagement(session, engagement_id, actor)


def actor_from_request(request: Request) -> Actor:
    from audit import get_actor

    return get_actor(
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
        return
    if len(ids) > 1:
        raise HTTPException(status_code=400, detail="Engagement id mismatch")
    actor = actor_from_request(request)
    engagement_id = next(iter(ids))
    await asyncio.to_thread(assert_member, engagement_id, actor)
