"""A client's applications, and the step tags that name them (PB-108).

Locks, always in this order: the process row, then the application. A tag takes
both, a removal only the application. So a removal that comes second sees the
tag, and a tag that comes second finds the application gone.
"""

from __future__ import annotations

import unicodedata
import uuid
from typing import Annotated, Any

from fastapi import HTTPException
from pydantic import AfterValidator, Field
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from audit import Actor, record_audit
from bpmn_utils import element_names
from db import now_iso
from db_models import ApplicationRow, EngagementRow, ProcessStateRow
from stream_ids import STREAM_LABELS
from system_catalog import SUGGESTED, VENDOR_ID_BY_NAME, VENDORS, Vendor

#: What a reader sees for a tag whose application is no longer there: its step
#: was deleted when the application was removed, and undo brought the step back.
REMOVED = "Removed application"
NAME_LENGTH = 120
_STEPS_LISTED = 5  # of each process, when a removal is refused


def _one_line(value: str) -> str:
    text = " ".join(value.split())
    if any(unicodedata.category(ch) == "Cc" for ch in text):
        raise ValueError("must not contain control characters")
    if len(text) > NAME_LENGTH:
        raise ValueError(f"must be at most {NAME_LENGTH} characters")
    return text


def _filled(value: str) -> str:
    if not value:
        raise ValueError("must not be empty")
    return value


OneLine = Annotated[str, Field(max_length=1000), AfterValidator(_one_line)]
Name = Annotated[OneLine, AfterValidator(_filled)]


def applications(session: Session, engagement_id: str) -> list[ApplicationRow]:
    return list(
        session.exec(
            select(ApplicationRow)
            .where(ApplicationRow.engagement_id == engagement_id)
            .order_by(func.lower(ApplicationRow.name), col(ApplicationRow.id))
        ).all()
    )


def suggestions(owned: list[ApplicationRow]) -> list[Vendor]:
    """The vendors this client does not have, by id or under the same name."""
    ids = {row.id for row in owned}
    names = {row.name.casefold() for row in owned}
    return [
        vendor
        for vendor in SUGGESTED
        if vendor.id not in ids and vendor.name.casefold() not in names
    ]


def with_names(
    session: Session, engagement_id: str, element_meta: dict | None
) -> dict[str, dict]:
    """A copy of the step tags for a reader: names where the ids were."""
    names = {row.id: row.name for row in applications(session, engagement_id)}
    return {
        step: {
            **entry,
            "systems": [names.get(i, REMOVED) for i in entry.get("systems") or []],
        }
        for step, entry in (element_meta or {}).items()
    }


def _insert(
    session: Session, engagement_id: str, actor: Actor, app_id: str, facts: dict
) -> bool:
    """False when the id or the name is taken; then nothing is written."""
    now = now_iso()
    added = session.execute(
        insert(ApplicationRow)
        .values(
            engagement_id=engagement_id,
            id=app_id,
            created_at=now,
            updated_at=now,
            **{"in_use_since_approximate": False, **facts},
        )
        # Also waits for someone who is adding or removing the same one.
        .on_conflict_do_nothing()
        .returning(col(ApplicationRow.id))
    ).first()
    if added is None:
        return False
    record(session, engagement_id, actor, "added", app_id, {"name": facts["name"]})
    return True


def add_application(
    session: Session, engagement_id: str, actor: Actor, facts: dict[str, Any]
) -> str:
    """The new application's id. 409 when the client has one with this name."""
    own_id = f"app-{uuid.uuid4().hex[:12]}"
    vendor_id = VENDOR_ID_BY_NAME.get(facts["name"].casefold())
    for app_id in filter(None, (vendor_id, own_id)):
        if _insert(session, engagement_id, actor, app_id, facts):
            return app_id
    raise name_taken(session, engagement_id, facts["name"])


def name_taken(session: Session, engagement_id: str, name: str) -> HTTPException:
    there = session.exec(
        select(ApplicationRow.name).where(
            ApplicationRow.engagement_id == engagement_id,
            func.lower(ApplicationRow.name) == func.lower(name),
        )
    ).first()
    return HTTPException(
        status_code=409,
        detail=f"“{there or name}” is already in the inventory. "
        "Use that one, or choose another name.",
    )


def tag_step(
    session: Session,
    engagement_id: str,
    actor: Actor,
    wanted: list[str],
    current: list[str],
) -> list[str]:
    """The ids to store on a step. The caller holds the process row's lock.

    An id must be in the inventory, on this step already, or a vendor's; a
    vendor's is added.
    """
    ids = list(dict.fromkeys(wanted))
    asked = set(ids) - set(current)
    for vendor_id in sorted(asked & VENDORS.keys()):
        facts = {"name": VENDORS[vendor_id].name}
        _insert(session, engagement_id, actor, vendor_id, facts)
    # Compared here, not in SQL: an id a browser sends can hold a character
    # that Postgres refuses.
    known = session.exec(
        select(ApplicationRow.id).where(ApplicationRow.engagement_id == engagement_id)
    ).all()
    held = session.exec(
        select(ApplicationRow.id)
        .where(
            ApplicationRow.engagement_id == engagement_id,
            col(ApplicationRow.id).in_(asked.intersection(known)),
        )
        .order_by(ApplicationRow.id)
        .with_for_update(read=True, key_share=True)
    ).all()
    missing = asked.difference(held)
    for vendor_id in sorted(missing & VENDORS.keys()):
        # Not added, so its name is another application's.
        raise name_taken(session, engagement_id, VENDORS[vendor_id].name)
    if missing:
        raise HTTPException(
            status_code=422,
            detail="An application you chose is no longer in the inventory. "
            "Reload to see the current list.",
        )
    return ids


def uses(session: Session, engagement_id: str, app_id: str) -> list[str]:
    """Where steps name this application: one sentence for each process.

    Only steps on the map now, also in a process that is switched off.
    """
    engagement = session.get_one(EngagementRow, engagement_id)
    labels = {
        item["type"]: item.get("label")
        for item in engagement.value_streams_config or []
        if isinstance(item, dict) and item.get("type")
    }
    found: list[str] = []
    for state in session.exec(
        select(ProcessStateRow)
        .where(ProcessStateRow.engagement_id == engagement_id)
        .order_by(ProcessStateRow.stream_type)
    ).all():
        on_map = element_names(state.bpmn_xml)
        steps = [
            f"“{entry.get('label') or on_map[step]}”"
            for step, entry in (state.element_meta or {}).items()
            if step in on_map and app_id in (entry.get("systems") or [])
        ]
        if not steps:
            continue
        kind = state.stream_type
        more = len(steps) - _STEPS_LISTED
        listed = ", ".join(steps[:_STEPS_LISTED])
        found.append(
            f"{labels.get(kind) or STREAM_LABELS.get(kind, kind)}: {listed}"
            + (f" and {more} more" if more > 0 else "")
            + "."
        )
    return found


def record(
    session: Session,
    engagement_id: str,
    actor: Actor,
    what: str,
    app_id: str,
    detail: dict[str, Any],
) -> None:
    record_audit(
        session,
        actor,
        action=f"application.{what}",
        artefact_type="application",
        artefact_id=app_id,
        engagement_id=engagement_id,
        detail=detail,
    )
