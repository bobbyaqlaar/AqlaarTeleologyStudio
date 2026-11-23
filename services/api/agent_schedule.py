from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta
from typing import Protocol

from fastapi import HTTPException
from sqlmodel import Session, select
import hmac

# Keep bare import for `uvicorn --app-dir`; mixing `db_models` and
# `services.api.db_models` can double-register SQLModel tables.
from db_models import AgentScheduleRow

JOB_TYPES = frozenset({"process-tags", "ontology-links"})


class AgentScheduleMutable(Protocol):
    interval_hours: int
    last_run_at: datetime | None
    next_due_at: datetime | None


def cron_secret_ok(header: str | None) -> bool:
    expected = os.getenv("OTS_CRON_SECRET")
    if not expected:
        return False
    if header is None:
        return False
    try:
        return hmac.compare_digest(header.encode("utf-8"), expected.encode("utf-8"))
    except Exception:
        return False


def require_cron_secret(header: str | None) -> None:
    expected = os.getenv("OTS_CRON_SECRET")
    if not expected:
        raise HTTPException(status_code=503, detail="OTS_CRON_SECRET is not configured")
    if header is None or not hmac.compare_digest(
        header.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Invalid cron secret")


def select_due_schedules(
    session: Session, *, now: datetime, limit: int = 20
) -> list[AgentScheduleRow]:
    statement = (
        select(AgentScheduleRow)
        .where(AgentScheduleRow.enabled.is_(True))
        .where(
            (AgentScheduleRow.next_due_at == None)  # noqa: E711
            | (AgentScheduleRow.next_due_at <= now)
        )
        .order_by(AgentScheduleRow.next_due_at.asc().nullsfirst())
        .limit(limit)
    )
    return list(session.exec(statement).all())


def mark_run_success(row: AgentScheduleMutable, now: datetime) -> None:
    row.last_run_at = now
    row.next_due_at = now + timedelta(hours=row.interval_hours)
    if hasattr(row, "updated_at"):
        setattr(row, "updated_at", now)


def mark_run_failure(row: AgentScheduleMutable, now: datetime) -> None:
    row.next_due_at = now + timedelta(hours=1)
    if hasattr(row, "updated_at"):
        setattr(row, "updated_at", now)


def is_within_floor(
    row: AgentScheduleMutable, now: datetime, floor_minutes: int = 5
) -> bool:
    if row.last_run_at is None:
        return False
    return now - row.last_run_at < timedelta(minutes=floor_minutes)


def upsert_schedule_row(
    row: AgentScheduleRow | None,
    *,
    engagement_id: str,
    stream_type: str,
    job_type: str,
    enabled: bool,
    interval_hours: int,
    now: datetime,
) -> AgentScheduleRow:
    schedule = row or AgentScheduleRow(
        id=f"ags-{uuid.uuid4().hex[:12]}",
        engagement_id=engagement_id,
        stream_type=stream_type,
        job_type=job_type,
    )
    schedule.enabled = enabled
    schedule.interval_hours = interval_hours
    if enabled and schedule.next_due_at is None:
        schedule.next_due_at = now
    schedule.updated_at = now
    return schedule
