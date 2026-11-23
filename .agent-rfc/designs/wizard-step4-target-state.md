---
status: active
scope:
  - apps/web/components/teleology/**
  - apps/web/components/streams/stream-chip-bar.tsx
  - apps/web/app/engagements/[id]/teleology/**
  - apps/web/lib/**
  - services/api/teleology_router.py
  - services/api/agents_router.py
  - services/api/db_models.py
  - services/api/migrations/versions/**
  - services/api/tests/test_step4_target_state.py
---
# Consultant Discovery Wizard — Step 4 (Target State · Teleology)

Locked Step 0 blueprint slice for Step 4 (`target-state` / PB-090). Reworks Teleology into consultant-facing Target State: measurable objectives (KPI / current / target / horizon / owner) first; custom/copied processes from Steps 1–3; StatusBanner + CSS tokens; WizardFooter-only progression.

## Problem

1. **Wrong wizard chrome**: `teleology/page.tsx` uses `currentStep="teleology"` (legacy), title `"Teleology matrix"`, breadcrumb `"Teleology"`, and header CTAs (`View ontology` / `Load streams`) competing with `WizardFooter`.
2. **Canonical-stream-only UI**: `StreamChipBar` + `VALUE_STREAM_META[streamType]` crash/omit `custom-*`; `loadedStreams: ValueStreamType[]` rejects custom; matrix/row editor index `VALUE_STREAM_META` / `FUNCTION_UNIT_MAP` only.
3. **Enterprise Functions ignored**: add-row picker and labels use static `FUNCTION_UNITS`, not `engagement.enterpriseFunctions` (client renames + `custom-*`).
4. **PB-090 — free-text lists can't hold commitments**: `goals` / `gaps` / `ambitions` are `string[]`; workshop needs objectives with KPI, current value, target, horizon, owner.
5. **Ad-hoc status**: raw `<p>{statusMessage}</p>`; no `notifyWizardProgressChanged`; `"Continue to review"` / `"View alignment"` header CTAs bypass WizardFooter → Gap Analysis.
6. **AI draft rejects custom streams**: `draft_teleology` still calls `validate_stream`.

## Approach

### 1. Route & shell (`teleology/page.tsx`)
- `currentStep="target-state"`, title `Target State`, breadcrumbs Scope → … → Target State.
- Pass `enterpriseFunctions`, `functionUnits`, stream displays (via `resolveStreamDisplay`), loaded stream ids as `string[]` (enabled + baselineLoaded / custom).
- Remove header `actions` competing CTAs (WizardFooter → Gap Analysis).

### 2. Stream filter + workspace chrome
- Widen `StreamChipBar` to `streams: string[]`, optional `streamDisplays`, labels from display meta (not `VALUE_STREAM_META` alone).
- `TeleologyWorkspace`: `StatusBanner`; plain-English copy ("Target outcomes", "Draft with AI"); remove Continue-to-review / View-alignment header links; `notifyWizardProgressChanged` after successful mutations; `enterpriseFunctions` for add-row + labels.
- Empty custom process: explicit empty objectives state (not fake baseline rows).

### 3. Measurable objectives (PB-090)
- Add `objectives: TeleologyObjective[]` JSONB on `teleology_rows` (Alembic migration).
- Shape: `{ id, statement, kpi?, currentValue?, targetValue?, horizon?, ownerFunctionId? }`.
- On write: persist `objectives` and **project** `goals = [o.statement for o in objectives]` so alignment / workshop / export / goal-links keep reading `goals` (`single-source-of-truth` + no silent break).
- On read: if `objectives` empty and `goals` non-empty, synthesize display objectives from goal strings (not written until save).
- `TeleologyRowEditor`: primary **Objectives** editor (statement + measure fields); Gaps / Ambitions / Org themes remain; labels plain English.
- Matrix: column **Objectives** (count); resolve stream/function labels via `resolveStreamDisplay` / `resolveEnterpriseFunctions`.

### 4. Backend
- `teleology_router`: Pydantic models for objectives; add-function-row validates stream via `validate_stream_or_custom` and function id against engagement `enterprise_functions` (or library).
- `_loaded_stream_types` already uses `ValueStreamRow.baseline_loaded` — custom streams with `baselineLoaded: true` auto-get stream rows.
- `agents_router.draft_teleology`: `validate_stream_or_custom`.
- Tests in `test_step4_target_state.py`.

### 5. Blueprint
1. Design + Alembic `objectives` column + API models.
2. Frontend page/workspace/chip-bar/matrix/row-editor + objectives UI.
3. shell-type coverage; npm test + pytest.

## Pillars

- P1 applies — This design before source edits.
- P2 applies — Reuses StreamChipBar, StatusBanner, resolveEnterpriseFunctions, resolveStreamDisplay, teleology_router; 0 new packages. Minimal JSONB column + UI.
- P3 gap — PB-103.
- P4 applies — API tests custom stream draft + objectives round-trip + function validation; web shell-type + unit helpers.
- P7 applies — Pydantic V2; async FastAPI where touched; strict TS; `use client` on interactive.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 applies — Existing draft-teleology LLM path; only stream validation widened; still via `services/api/llm.py`.
- P11 applies — Objective statements / KPI strings treated as data; React-escaped.
- P12 applies — No secrets.
- P13 applies — No weakened gates; goals projection keeps downstream consumers honest.
- P14 applies — Extend shell-type pins; sync goals from objectives so goldens reading goals stay meaningful.
- P15 applies — Empty objectives ≠ load failure ≠ no streams loaded (three states).
- P16 applies — Failed save keeps prior draft in editor; StatusBanner error; Retry on load.

## Deviations

none

## Dependencies

none

## Levers

- `intuitive-journey` — Target State plain English; WizardFooter only Continue.
- `single-source-of-truth` — objectives primary; goals projected; enterpriseFunctions for owners.
- `validate-on-the-receiving-side` — validate_stream_or_custom + enterprise function ids on add-row.
- `failure-is-not-a-result` — empty custom ≠ fabricated outcomes.
- `no-redundant-artifacts` — Drop header Continue-to-review / View-alignment / View-ontology.
- `matches-the-existing-component-language` — StatusBanner + CSS tokens.
- `ambiguous-signals` — Distinct empty / load-fail / auth states.
- `test-the-contract` — objectives round-trip, custom draft-teleology, CSS purity.

## Sign-off

- Reviewer: builder self-check (Step 4 slice)
- Date: 2026-11-22
- Gates: `npm test` (110 pass); `pytest services/api/tests/test_step4_target_state.py` (4 pass); ruff/eslint Step 4 files clean; Alembic `c8e4f1a2b3d0` applied
- Follow-up from exploration: org-theme CSS tokens (`--org-*`); draft-teleology `sourceIndustry` for copied streams
- Levers pass count at sign-off: 0 open findings
- Status: ready for owner review before Step 5
