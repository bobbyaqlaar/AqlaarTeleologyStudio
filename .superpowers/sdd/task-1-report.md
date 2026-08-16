# Task 1 Report — Migration + model + due helpers

## Status

Implemented Task 1 on `feat/pb-020-agent-scheduling`.

## Changes

- Added Alembic migration `services/api/migrations/versions/e1a2b3c4d5f6_agent_schedules.py`
- Added `AgentScheduleRow` to `services/api/db_models.py`
- Added `services/api/agent_schedule.py` with:
  - `JOB_TYPES`
  - `cron_secret_ok()`
  - `require_cron_secret()`
  - `select_due_schedules()`
  - `mark_run_success()`
  - `mark_run_failure()`
  - `is_within_floor()`
- Added helper tests in `services/api/tests/test_agent_schedules.py`

## TDD Notes

- Wrote tests first.
- Verified red state before implementation:
  - `ModuleNotFoundError: No module named 'services.api.agent_schedule'`
- Implemented minimal code to satisfy tests.
- Verified green state after implementation.

## Verification

### Tests

```bash
uv run --with-requirements services/api/requirements.txt pytest services/api/tests/test_agent_schedules.py -v
```

Result: `5 passed`

### Syntax

```bash
uv run --with-requirements services/api/requirements.txt python -m py_compile services/api/db_models.py services/api/agent_schedule.py services/api/tests/test_agent_schedules.py services/api/migrations/versions/e1a2b3c4d5f6_agent_schedules.py
```

Result: success

### Lints

`ReadLints` reported no errors on changed files.

## Code DB Sync

Synced changed files into local `cursor_code_db`:

- `services/api/db_models.py`
- `services/api/agent_schedule.py`
- `services/api/tests/test_agent_schedules.py`
- `services/api/migrations/versions/e1a2b3c4d5f6_agent_schedules.py`

Notes:

- Existing `code_structures` schema in local DB lacks `code_embedding`.
- Existing local Postgres install also lacks `pgvector` extension files, so embeddings could not be populated.
- Hashes + structural nodes were updated successfully with current schema.

## Concerns

- `select_due_schedules()` currently has no direct DB-backed test in this task slice.
- Local code-index DB schema differs from requested ideal schema (`code_embedding` absent).

## Commit

Planned commit message:

`feat(api): agent_schedules table and due-run helpers`
Status: DONE

Commits:
- a32f94a feat(ingest): SHACL shapes beside Python TTL validate

One-line test summary: 3 unit tests for SHACL helper passed; ingest validate smoke OK.

Concerns: None

Report file path: .superpowers/sdd/task-1-report.md
## Task 1 — follow-up fixes

- Fixed `updated_at` non-nullable: added model default (datetime.now(timezone.utc)) and DB server_default `sa.func.now()` in `services/api/db_models.py`.
- Removed fragile import fallback; use explicit `from services.api.db_models import AgentScheduleRow` in `services/api/agent_schedule.py`.
- Added DB-backed test `test_select_due_schedules_db_limits_and_orders` in `services/api/tests/test_agent_schedules.py` covering enabled/due/null ordering and limit.
- Tests run: `6 passed`.
- Commit: 91fb232 — "fix(agent_schedules): set updated_at defaults; explicit import; add select_due_schedules DB test"

## Follow-up patch

- Added DB migration default: `updated_at` column in `agent_schedules` now has `server_default=sa.text("now()")` to match model `server_default=sa.func.now()`. Commit: TBD (see git log).

