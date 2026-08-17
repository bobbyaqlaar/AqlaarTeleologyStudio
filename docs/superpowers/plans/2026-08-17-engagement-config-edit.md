# Engagement Config Edit (PB-023) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Consultant PATCH for engagement function units + value streams (labels, order, soft enable/disable); overview Config UI; soft-disable keeps stream rows and process data.

**Architecture:** Extend `value_streams_config` entries with `enabled` (default true). `PATCH /api/v1/engagements/{id}/config` validates and upserts JSONB + creates missing `ValueStreamRow`s. GET engagement returns config with `enabled`. Web Config panel on overview. No hard-delete.

**Tech Stack:** FastAPI, SQLModel, Next.js, existing profiles/function_units catalogs.

**Spec:** `docs/superpowers/specs/2026-08-17-engagement-config-edit-design.md`

## Global Constraints

- Soft-remove only: `enabled: false` — never delete `value_streams` / `process_states` / Fuseki graphs.
- Hard-delete out of scope.
- `functionUnits`: non-empty ordered subset of `FUNCTION_UNIT_LIBRARY` / `FUNCTION_UNIT_IDS`.
- `valueStreams`: ≥1 enabled; unique types; non-empty labels.
- Consultant for PATCH; industry slug not editable.
- Missing `enabled` in stored JSON → treat as `true` on read.
- Warn (UI) when disabling `baselineLoaded` stream — still allowed.

---

## File map

| File | Role |
|------|------|
| `services/api/engagements_router.py` | PATCH config; enrich GET `_to_model` with `enabled` |
| `services/api/models` section in router or `models.py` | Request/response with `enabled` |
| `services/api/tests/test_engagement_config.py` | Validation + soft-disable preserves rows |
| `apps/web/lib/types/index.ts` | `enabled` on `ValueStreamConfig` / streams |
| `apps/web/lib/api` or `engagement-service` | `updateConfig` |
| `apps/web/components/engagements/engagement-config-panel.tsx` | UI |
| `apps/web/app/engagements/[id]/page.tsx` | Mount panel |
| Docs + backlog archive | UserManual, SPECS, PB-023 |

---

### Task 1: API — models, PATCH config, GET `enabled`

**Files:** `engagements_router.py` (models + `_to_model` + new route), tests

**Interfaces:**
- `ValueStreamConfigModel`: `type`, `label`, `enabled: bool = True`
- `UpdateEngagementConfigRequest`: `function_units`, `value_streams` (aliases camelCase)
- `PATCH /{engagement_id}/config` → `EngagementModel`
- Helpers: `_normalize_config(...)`, `_ensure_stream_rows(session, engagement_id, types)`

- [ ] **Step 1: Failing tests**

```python
# services/api/tests/test_engagement_config.py
def test_rejects_empty_function_units():
    ...

def test_rejects_unknown_function_unit():
    ...

def test_rejects_zero_enabled_streams():
    ...

def test_soft_disable_keeps_value_stream_row(session_or_client):
    # create eng with o2c row; PATCH o2c enabled=false; assert ValueStreamRow still exists
    ...
```

Use TestClient patterns from `test_agent_schedules.py` if helpful; otherwise unit-test validators + a DB session against local Postgres if available.

- [ ] **Step 2: Run — expect FAIL**

`uv run --with-requirements services/api/requirements.txt pytest services/api/tests/test_engagement_config.py -v`

- [ ] **Step 3: Implement**

1. Extend `ValueStreamConfigModel` with `enabled: bool = True`.
2. `_to_model`: when building `value_stream_config`, map `enabled` from each config dict (`s.get("enabled", True)`).
3. Optionally add `enabled` to `ValueStreamModel` by joining config map by type (spec preference: enrich streams). **Do both:** config list + each `valueStreams[]` item gets `enabled` + `label` if model allows — if `ValueStreamModel` lacks label, add optional `label` and `enabled`.
4. `PATCH /{id}/config`:
   - `require_consultant`
   - Validate units/streams
   - Write JSONB (persist `enabled` keys)
   - For every type in payload: if no `ValueStreamRow`, create one (unloaded)
   - Do **not** delete rows for disabled types
   - `record_audit`, bump `updated_at`, return `_to_model`

- [ ] **Step 4: Tests PASS**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(api): PATCH engagement config with soft-disable streams"
```

---

### Task 2: Web types + service + Config panel

**Files:**
- `apps/web/lib/types/index.ts` — `ValueStreamConfig.enabled?; ValueStream.enabled?; ValueStream.label?`
- `apps/web/lib/services/engagement-service.ts` or new `lib/api/engagement-config-service.ts` — `updateConfig`
- `apps/web/components/engagements/engagement-config-panel.tsx`
- `apps/web/app/engagements/[id]/page.tsx`

**UI:**
- Load from `engagement.functionUnits` + `engagement.valueStreamConfig` (fallback build from `valueStreams` with enabled true).
- Units: checkbox list from full library (`FUNCTION_UNIT_IDS` / constants), preserve order (checked order = saved order); ≥1 required.
- Streams: editable label, up/down reorder, enable switch; Add stream from `STREAM` catalog types not in list.
- Archived section: `enabled === false` with Re-enable.
- Save → PATCH; show warning text if turning off a loaded stream.
- Consultant-only save (`canEditAll` / role).

- [ ] **Step 1: Implement panel + mount** (below or beside `AgentSchedulePanel`)

- [ ] **Step 2: tsc filter**

`cd apps/web && ./node_modules/.bin/tsc --noEmit -p tsconfig.json 2>&1 | rg "engagement-config|ValueStreamConfig|engagements/\[id\]" || true`

- [ ] **Step 3: Commit**

```bash
git commit -m "feat(web): engagement config panel for units and streams"
```

---

### Task 3: Docs + archive PB-023

**Files:** UserManual (engagement config), SPECS, PRODUCT_BACKLOG (remove PB-023), PRODUCT_ARCHIVE, mark design spec Implemented + Done when.

- [ ] **Step 1: Docs**
- [ ] **Step 2: Commit**

```bash
git commit -m "docs: archive PB-023 engagement config edit"
```

---

## Spec coverage

| Spec item | Task |
|-----------|------|
| PATCH + validation + audit | 1 |
| GET `enabled` / config | 1 |
| Soft-disable keeps rows | 1 |
| Config UI + archived | 2 |
| Docs archive | 3 |
| Hard-delete | Out of scope |

## Placeholder scan

No TBD; stream catalog = `STREAM_TYPES` / `STREAM_LABELS` from shared constants on web + API.

---

## Execution

Prefer sequential tasks. Commit per execution mode.
