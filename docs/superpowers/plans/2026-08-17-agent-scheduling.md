# Agent Scheduling (PB-020) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-engagement schedule prefs for `process-tags` + `ontology-links`; external cron calls secured `POST /api/v1/agents/run-due`; thin engagement overview UI.

**Architecture:** Postgres `agent_schedules` rows store enable/interval/next_due. Consultant GET/PUT prefs. Cron hits `run-due` with `X-OTS-Cron-Secret`; runner selects due rows (limit 20), reuses existing draft helpers, audits as system actor `cron`, updates timestamps (success → next interval; failure → +1h).

**Tech Stack:** FastAPI, SQLModel, Alembic, Next.js, existing `agents_router` draft endpoints.

**Spec:** `docs/superpowers/specs/2026-08-17-agent-scheduling-design.md`

## Global Constraints

- Job types **now:** `process-tags`, `ontology-links` only.
- Scheduler: **external cron only** — no APScheduler in API process.
- Auth `run-due`: header `X-OTS-Cron-Secret` must equal env `OTS_CRON_SECRET`; if secret unset → **503**.
- Schedules default **off**; default interval **24** hours when enabled.
- On success: `last_run_at=now`, `next_due_at=now+interval_hours`.
- On failure: `next_due_at=now+1 hour`.
- Skip if `last_run_at` within **5 minutes** (double-cron guard).
- Never auto-approve drafts; reuse existing draft logic.
- Event triggers in web remain additive.
- Alembic `down_revision` for new migration: `d5f8b2a1c3e4`.

---

## File map

| File | Role |
|------|------|
| `services/api/migrations/versions/<rev>_agent_schedules.py` | Create `agent_schedules` |
| `services/api/db_models.py` | `AgentScheduleRow` |
| `services/api/models.py` | Schedule request/response models |
| `services/api/agent_schedule.py` | Due selection + timestamp helpers + cron secret check |
| `services/api/engagements_router.py` (or new thin router) | GET/PUT `…/agent-schedules` |
| `services/api/agents_router.py` | `POST /run-due`; factor shared draft runners if needed |
| `services/api/tests/test_agent_schedules.py` | Unit/API tests |
| `apps/web/lib/api/agent-schedule-service.ts` | Client for GET/PUT |
| `apps/web/components/engagements/agent-schedule-panel.tsx` | Thin UI |
| `apps/web/app/engagements/[id]/page.tsx` | Mount panel |
| `.env.example`, `docs/OPERATIONS.md`, SPECS, backlog archive | Docs |

---

### Task 1: Migration + model + due helpers

**Files:**
- Create: `services/api/migrations/versions/e1a2b3c4d5f6_agent_schedules.py` (use a unique rev id; `down_revision = 'd5f8b2a1c3e4'`)
- Modify: `services/api/db_models.py`
- Create: `services/api/agent_schedule.py`
- Create: `services/api/tests/test_agent_schedules.py` (helpers first)

**Interfaces:**
- Produces:
  - `AgentScheduleRow` table columns per spec
  - `JOB_TYPES = frozenset({"process-tags", "ontology-links"})`
  - `cron_secret_ok(header: str | None) -> bool` / `require_cron_secret(header) -> None` raises 401/503
  - `select_due_schedules(session, *, now, limit=20) -> list[AgentScheduleRow]`
  - `mark_run_success(row, now)` / `mark_run_failure(row, now)`
  - `is_within_floor(row, now, floor_minutes=5) -> bool`

- [ ] **Step 1: Failing tests for helpers**

```python
# services/api/tests/test_agent_schedules.py
from datetime import datetime, timedelta, timezone

from services.api.agent_schedule import (
    is_within_floor,
    mark_run_failure,
    mark_run_success,
)


def test_mark_success_sets_next_due_by_interval():
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, last_run_at=None, next_due_at=now)
    mark_run_success(row, now)
    assert row.last_run_at == now
    assert row.next_due_at == now + timedelta(hours=24)


def test_mark_failure_backs_off_one_hour():
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(interval_hours=24, next_due_at=now)
    mark_run_failure(row, now)
    assert row.next_due_at == now + timedelta(hours=1)


def test_within_floor():
    now = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)
    row = _fake_row(last_run_at=now - timedelta(minutes=2))
    assert is_within_floor(row, now) is True
```

(Provide `_fake_row` as a simple namespace/object or AgentScheduleRow instance without DB.)

- [ ] **Step 2: Run — expect FAIL**

`uv run --with-requirements services/api/requirements.txt pytest services/api/tests/test_agent_schedules.py -v`

- [ ] **Step 3: Migration + `AgentScheduleRow` + `agent_schedule.py`**

Table: `id`, `engagement_id` FK cascade, `stream_type`, `job_type`, `enabled` default false, `interval_hours` default 24, `last_run_at`, `next_due_at`, `updated_at`. Unique `(engagement_id, stream_type, job_type)`.

`require_cron_secret`: if `OTS_CRON_SECRET` empty/missing → HTTP 503; if header mismatch → 401.

`select_due_schedules`: `enabled` and (`next_due_at` is null or `<= now`), order by `next_due_at` nulls first, limit 20.

- [ ] **Step 4: Tests PASS**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(api): agent_schedules table and due-run helpers"
```

---

### Task 2: Engagement schedule GET/PUT + run-due endpoint

**Files:**
- Modify: `services/api/models.py`
- Modify: `services/api/engagements_router.py` (preferred) **or** small `agent_schedules_router.py` included from `main.py`
- Modify: `services/api/agents_router.py`
- Extend: `services/api/tests/test_agent_schedules.py`

**Interfaces:**
- `GET /api/v1/engagements/{id}/agent-schedules` → list
- `PUT /api/v1/engagements/{id}/agent-schedules` body: `{ schedules: [{ streamType, jobType, enabled, intervalHours }] }` consultant-only; upsert; when enabling and `next_due_at` null → set `next_due_at=now`
- `POST /api/v1/agents/run-due` → process due jobs

**run-due loop (locked):**

1. `require_cron_secret`
2. `rows = select_due_schedules(...)`
3. For each row: if `is_within_floor` → skip; else call internal runner:
   - `process-tags` → existing draft_process_tags logic with Actor `cron` (Consultant-equivalent system) — extract core into `_run_draft_process_tags(engagement_id, stream_type, actor)` callable from both HTTP and run-due **or** invoke shared service function
   - `ontology-links` → same pattern; if graph empty, count as success no-op
4. On exception: `mark_run_failure`; else `mark_run_success`; `record_audit`
5. Return `{ processed, succeeded, failed, skipped, results: [{ id, jobType, status, detail? }] }`

**Important:** Do not require ConsultantDep on `run-due`. Build `Actor(id="cron", name="Cron", role="consultant", function_units=[])` or whatever `Actor` allows for audit.

- [ ] **Step 1: Tests**

```python
def test_run_due_rejects_missing_secret(monkeypatch, client):
    monkeypatch.delenv("OTS_CRON_SECRET", raising=False)
    # POST /api/v1/agents/run-due → 503

def test_run_due_rejects_bad_secret(monkeypatch, client):
    monkeypatch.setenv("OTS_CRON_SECRET", "good")
    # header wrong → 401

def test_put_schedule_enables_sets_next_due(...):
    # if using DB fixtures; else unit-test upsert helper
```

If FastAPI TestClient not established in repo, prefer unit tests for `require_cron_secret` + integration-style tests with mocked session; at minimum test secret helper and due selection with in-memory/SQLModel if available.

- [ ] **Step 2: Implement routers + wire `main.py` if new router**

- [ ] **Step 3: Tests PASS**

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(api): agent schedule prefs and cron run-due endpoint"
```

---

### Task 3: Web UI — schedule panel on engagement overview

**Files:**
- Create: `apps/web/lib/api/agent-schedule-service.ts`
- Create: `apps/web/components/engagements/agent-schedule-panel.tsx`
- Modify: `apps/web/app/engagements/[id]/page.tsx`
- Types in `apps/web/lib/types` if needed

**UI behavior:**
- Client component panel: for each stream in `engagement.valueStreams` (prefer those with `baselineLoaded`, still show others disabled/hint), two toggles: Process tags / Ontology links + number input interval hours (min 1).
- Load via GET on mount; Save button → PUT.
- Copy: “Runs when ops cron calls the API; drafts only — review before accept.”
- Show `lastRunAt` if present (optional small text).
- Consultant-only edit (`useRole().canEdit` or equivalent); stakeholders read-only/hide save.

- [ ] **Step 1: Implement service + panel + mount under overview cards**

- [ ] **Step 2: tsc filter**

`cd apps/web && ./node_modules/.bin/tsc --noEmit -p tsconfig.json 2>&1 | rg "agent-schedule|engagements/\[id\]|AgentSchedule" || true`

- [ ] **Step 3: Commit**

```bash
git commit -m "feat(web): engagement agent schedule panel"
```

---

### Task 4: Docs + archive PB-020

**Files:**
- `.env.example` — `OTS_CRON_SECRET=`
- `docs/OPERATIONS.md` — cron curl example every 15–60m
- `docs/SPECS.md` — scheduling note under agents
- `docs/UserManual.md` — short engagement schedules blurb
- `docs/PRODUCT_BACKLOG.md` — remove PB-020; refresh suggested next
- `docs/PRODUCT_ARCHIVE.md` — PB-020 evidence
- Spec status → Implemented; Done when checked

- [ ] **Step 1: Docs edits**
- [ ] **Step 2: Commit**

```bash
git commit -m "docs: archive PB-020 agent scheduling"
```

---

## Spec coverage

| Spec item | Task |
|-----------|------|
| `agent_schedules` migration/model | 1 |
| Due helpers + secret/503/401 | 1–2 |
| GET/PUT prefs | 2 |
| `run-due` + reuse drafts | 2 |
| Overview UI | 3 |
| env + OPERATIONS + archive | 4 |
| Other agents / APScheduler | Out of scope |

## Placeholder scan

No TBD; migration rev id may be generated by implementer but must parent `d5f8b2a1c3e4`.

---

## Execution

Prefer sequential tasks. Commit when user asks unless execution mode says otherwise.
