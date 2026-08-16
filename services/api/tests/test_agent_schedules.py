from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from services.api.agent_schedule import (
    require_cron_secret,
    is_within_floor,
    mark_run_failure,
    mark_run_success,
)


def _fake_row(
    *,
    interval_hours: int = 24,
    last_run_at: datetime | None = None,
    next_due_at: datetime | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        interval_hours=interval_hours,
        last_run_at=last_run_at,
        next_due_at=next_due_at,
    )


def test_mark_success_sets_next_due_by_interval() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, last_run_at=None, next_due_at=now)

    mark_run_success(row, now)

    assert row.last_run_at == now
    assert row.next_due_at == now + timedelta(hours=24)


def test_mark_failure_backs_off_one_hour() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, next_due_at=now)

    mark_run_failure(row, now)

    assert row.next_due_at == now + timedelta(hours=1)


def test_within_floor() -> None:
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(last_run_at=now - timedelta(minutes=2))

    assert is_within_floor(row, now) is True


def test_require_cron_secret_raises_503_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_CRON_SECRET", raising=False)

    with pytest.raises(HTTPException) as excinfo:
        require_cron_secret("anything")

    assert excinfo.value.status_code == 503


def test_require_cron_secret_raises_401_on_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OTS_CRON_SECRET", "good")

    with pytest.raises(HTTPException) as excinfo:
        require_cron_secret("bad")

    assert excinfo.value.status_code == 401
