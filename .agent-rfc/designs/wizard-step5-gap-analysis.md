---
status: active
scope:
  - apps/web/components/alignment/**
  - apps/web/components/reality/**
  - apps/web/app/engagements/[id]/alignment/**
  - apps/web/app/engagements/[id]/reality/**
  - apps/web/components/streams/stream-chip-bar.tsx
  - apps/web/lib/**
  - services/api/alignment_router.py
  - services/api/reality_router.py
  - services/api/gaps_router.py
  - services/api/agents_router.py
  - services/api/tests/test_step5_gap_analysis.py
---
# Consultant Discovery Wizard — Step 5 (Gap Analysis · Reality vs Target)

Locked Step 0 blueprint slice for Step 5 (`gap-analysis`). Reworks Alignment into prioritized Gap Analysis: side-by-side Reality (current evidence) vs Target (outcomes); lowest-score gaps first; custom/copied processes; StatusBanner + CSS tokens; WizardFooter-only progression to Initiatives.

## Problem

1. **Hardcoded score hues**: `score-badge.tsx`, `alignment-detail-panel.tsx`, `alignment-heatmap.tsx`, `solution-option-card.tsx` use `emerald-*` / `amber-*` / `red-*` / `violet`-adjacent literals.
2. **Canonical-stream-only UI**: `StreamChipBar` filtered by `VALUE_STREAM_ORDER`; `VALUE_STREAM_META[streamType]` / `FUNCTION_UNIT_MAP` crash or omit `custom-*` and client-renamed Enterprise Functions.
3. **Competing CTA**: page header `"View initiatives"` duplicates WizardFooter Continue → Initiatives.
4. **Ad-hoc status**: raw `<p>{statusMessage}</p>`; no `notifyWizardProgressChanged`.
5. **Backend**: `build_alignment_stream_slice` / `bridge_gaps` still `validate_stream` (rejects custom); report already loads any `baseline_loaded` stream but UI hides custom.
6. **Priority**: heatmap lists units in insertion order — not gap-priority (lowest alignment first). Copy still says "teleology" not Target State.

## Approach

### 1. Route & shell (`alignment/page.tsx`)
- Keep `currentStep="gap-analysis"`; breadcrumbs Scope → Target State → Gap Analysis; title `Gap Analysis`.
- Pass `enterpriseFunctions`, `functionUnits`, `streamDisplays`, loaded stream ids.
- Remove header `actions` (WizardFooter → Initiatives).

### 2. Workspace chrome + prioritization
- `AlignmentWorkspace`: accept streamDisplays + enterpriseFunctions; `StreamChipBar` over report stream ids (incl. custom); `StatusBanner`; plain-English copy (Reality / Target / Bridge gaps); `notifyWizardProgressChanged` after accept/bridge.
- Sort stream units by **score ascending** (worst gaps first); default select lowest-score unit.
- Heatmap + detail: resolve labels via `resolveStreamDisplay` / `resolveEnterpriseFunctions`.
- Detail panel: keep side-by-side Reality vs Target; rename Teleology → Target; gaps use `--status-warning-*`; score bars use `--status-success|warning|error-*`.

### 3. CSS-token score tones
- `scoreTone()` → semantic classes (`text-status-success-foreground`, `bg-status-success-*`, etc.).
- Solution option type badges → primary / status tokens (no emerald/amber).

### 4. Backend
- `alignment_router.build_alignment_stream_slice`: `validate_stream_or_custom`.
- `agents_router.bridge_gaps`: `validate_stream_or_custom`; resolve `sourceIndustry` for copied via `_draft_context_industry` (or shared helper) when building prompts.
- Types: widen `AlignmentStream.streamType` / `AlignmentUnit.functionUnit` to `string`.
- Reality workspace (coupled compare): widen stream chips + kill emerald flash; light chrome only (no competing CTAs if any).
- Tests: `test_step5_gap_analysis.py`.

### 5. Blueprint
1. Backend validation + tests.
2. Frontend page/workspace/heatmap/detail/score/solution cards + shell-type.
3. Gates.

## Pillars

- P1 applies — This design before source edits.
- P2 applies — Reuses alignment report, StreamChipBar, StatusBanner, score/heatmap; 0 new packages.
- P3 gap — PB-103.
- P4 applies — API custom-stream slice + bridge validation; web CSS-token purity + prioritization helper if extracted.
- P7 applies — Pydantic V2; strict TS; `use client` on interactive.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 applies — Existing bridge-gaps LLM; only stream validation / industry resolution widened.
- P11 applies — Labels/gaps treated as data.
- P12 applies — No secrets.
- P13 applies — No weakened gates.
- P14 applies — Extend shell-type pins for alignment components.
- P15 applies — Empty streams ≠ load failure ≠ zero-score unit (three states).
- P16 applies — Failed bridge/accept keep prior options; StatusBanner error; Retry on load.

## Deviations

none

## Dependencies

none

## Levers

- `intuitive-journey` — Gap Analysis plain English; WizardFooter only Continue.
- `single-source-of-truth` — enterpriseFunctions + streamDisplays for labels.
- `validate-on-the-receiving-side` — validate_stream_or_custom on alignment slice + bridge-gaps.
- `failure-is-not-a-result` — custom empty evidence shown, not hidden.
- `no-redundant-artifacts` — Drop View-initiatives header CTA.
- `matches-the-existing-component-language` — StatusBanner + status CSS tokens.
- `ambiguous-signals` — Prioritized low scores first; distinct empty/load/auth.
- `test-the-contract` — custom stream in report path, CSS purity, sort order.

## Sign-off

- Reviewer: builder self-check (Step 5 slice)
- Date: 2026-11-22
- Gates: `npm test` (111 pass); `pytest services/api/tests/test_step5_gap_analysis.py` (3 pass); ruff/eslint Step 5 files clean
- Follow-up from exploration: reality `validate_stream_or_custom` + `sourceIndustry`; empty baseline for custom; goals projected from Step 4 `objectives` in alignment + reality
- Levers pass count at sign-off: 0 open findings
- Status: ready for owner review before Step 6
