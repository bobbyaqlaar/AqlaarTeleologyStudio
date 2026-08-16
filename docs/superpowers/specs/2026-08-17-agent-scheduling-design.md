# Agent Scheduling (External Cron + Per-Engagement Prefs) — Design Spec

**Date:** 2026-08-17  
**Status:** Implemented  
**Backlog:** PB-020 (agent scheduling beyond event triggers)  
**Builds on:** Spec §16 drafting agents; `agent-trigger-service.ts` event triggers (baseline load / ontology ready); `services/api/agents_router.py`  
**Deferred:** Scheduling teleology / bridge-gaps / initiatives (product “2 later”)

---

## Goal

Run **process-tags** and **ontology-links** drafting agents on a **schedule** without requiring an open browser, while keeping **draft-then-verify** (no auto-approve).

Scheduler lives **outside** the API: ops cron (or CI) calls a secured **`run-due`** endpoint. Consultants configure **per-engagement** prefs in a thin UI.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Job types (now) | `process-tags`, `ontology-links` only |
| Job types (later) | Other §16 drafting agents — **out of this slice** |
| Scheduler runtime | **External cron** → `POST /api/v1/agents/run-due` |
| In-process APScheduler | **No** |
| Schedule storage | Per-engagement prefs in Postgres + thin UI |
| Default | Schedules **off** until consultant enables |
| Default interval when enabled | **24 hours** (editable) |
| Auth for `run-due` | Shared secret header `X-OTS-Cron-Secret` = `OTS_CRON_SECRET` |
| LLM paths | Reuse existing agent draft endpoints / internal helpers — no duplicate prompts |
| Auto-approve | Never — drafts only, same as today |

---

## Data model

Table `agent_schedules` (Alembic migration):

| Column | Type | Notes |
|--------|------|-------|
| `id` | text PK | uuid |
| `engagement_id` | text FK → engagements | cascade delete |
| `stream_type` | text | e.g. `o2c`; required for stream-scoped jobs |
| `job_type` | text | `process-tags` \| `ontology-links` |
| `enabled` | bool | default false |
| `interval_hours` | int | default 24; min 1 |
| `last_run_at` | timestamptz nullable | set after successful attempt |
| `next_due_at` | timestamptz nullable | computed on enable / after run |
| `updated_at` | timestamptz | |

**Uniqueness:** `(engagement_id, stream_type, job_type)` unique.

**Due rule:** `enabled = true` AND (`next_due_at` IS NULL OR `next_due_at` ≤ now()).

After a successful run: `last_run_at = now`, `next_due_at = now + interval_hours`.  
On failed run: leave `next_due_at` unchanged (or bump by short backoff — prefer **leave unchanged** so next cron retries; document). Prefer: set `next_due_at = now + min(1h, interval)` on failure to avoid hot-loop — **locked: on failure, set `next_due_at = now + 1 hour`** (cap spam).

---

## API

### Consultant prefs

| Method | Path | Behavior |
|--------|------|----------|
| `GET` | `/api/v1/engagements/{id}/agent-schedules` | List rows for engagement |
| `PUT` | `/api/v1/engagements/{id}/agent-schedules` | Upsert batch (consultant only): enable/interval per stream+job |

Creating engagement does **not** auto-insert rows; GET may return empty; PUT creates rows as needed. UI can seed toggles for loaded streams.

### Cron runner

| Method | Path | Behavior |
|--------|------|----------|
| `POST` | `/api/v1/agents/run-due` | Header `X-OTS-Cron-Secret` required. Select due rows (limit e.g. 20 per call). For each: invoke existing draft logic for that job; audit; update timestamps. Response: `{ processed, succeeded, failed, results[] }`. |

**Not** behind normal user ActorDep for identity — secret gate only. Still record audit as system actor `cron`.

**Idempotency:** skip row if `last_run_at` within a small floor (e.g. 5 minutes) even if due — belt against double cron.

---

## Job execution

| `job_type` | Action |
|------------|--------|
| `process-tags` | Same as today’s draft process tags for engagement+stream (suggestions stored as today) |
| `ontology-links` | Same as draft ontology links; no-op / skip if graph empty |

Event triggers in the web app **remain**; schedules are additive.

---

## UI

Thin panel on **engagement overview** (consultant):

- For each loaded stream (or all stream types in engagement config): toggles for Process tags / Ontology links + interval hours.
- Short copy: “Runs when ops cron calls the API; drafts only — review before accept.”
- No full job history UI this slice (optional last_run display if cheap).

---

## Ops

- `.env.example`: `OTS_CRON_SECRET=`
- `docs/OPERATIONS.md`: cron example  
  `curl -X POST -H "X-OTS-Cron-Secret: $OTS_CRON_SECRET" $API/api/v1/agents/run-due`
- Suggested cadence: every 15–60 minutes (runner itself decides due by `next_due_at`).

---

## Out of scope

- In-API APScheduler / background thread  
- Scheduling teleology, bridge-gaps, initiatives  
- Industry-standards `check`/`sync` in this endpoint  
- Full job queue, retries dashboard, multi-tenant worker fleet  
- Soft-fail secret missing in production — if secret unset, `run-due` returns **503**

---

## Done when

- [x] Migration + models for `agent_schedules`  
- [x] GET/PUT engagement schedules (consultant)  
- [x] `POST /agents/run-due` with secret; processes due `process-tags` + `ontology-links`  
- [x] Engagement overview thin schedule UI  
- [x] `.env.example` + OPERATIONS cron snippet  
- [x] SPECS note; PB-020 archived  
- [x] Basic tests: due selection, secret reject, enable→next_due

---

## Spec self-review

- No TBD on job types or scheduler placement.  
- Failure backoff locked (1h).  
- External cron + per-engagement prefs consistent.  
- “2 later” agents explicitly out of scope.  
- Event triggers preserved (additive).
