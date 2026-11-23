---
status: active
scope:
  - apps/web/app/engagements/[id]/streams/**
  - apps/web/components/process/**
  - apps/web/components/process-model/**
  - apps/web/components/bpmn/**
  - apps/web/components/ai/gap-suggestions-drawer.tsx
  - apps/web/components/streams/stream-tabs.tsx
  - apps/web/lib/**
  - services/api/process_router.py
  - services/api/process_model_router.py
  - services/api/gaps_router.py
  - services/api/agents_router.py
  - services/api/tests/test_step2_current_flow.py
---
# Consultant Discovery Wizard — Step 2 (Current Flow · End-to-End)

Locked Step 0 blueprint slice for Step 2 (`Current Flow`). Connects Step 1's vertical × process matrix (native, copied-vertical, and blank custom processes) and Enterprise Functions directory directly into the end-to-end Current Flow workspace, auto-derives participating functions from step tags, removes Step 2 sidebar/header clutter, and brings every Step 2 component onto CSS-configurable design tokens.

## Problem

1. **Custom processes created in Step 1 break on Step 2**:
   - `apps/web/app/engagements/[id]/streams/[streamId]/process/page.tsx` gates on `parseValueStreamId(streamId)` (canonical 5 IDs only), returning 404 for every `custom-*` process created in Step 1.
   - `StreamTabs` indexes `VALUE_STREAM_META[streamType]` directly (undefined for `custom-*` streams) and ignores client-configured stream labels and provenance (`Copied template · from <Vertical>`, `Custom`).
   - Backend endpoints `gaps_router.py` (`POST /gaps/{eng}/{stream}/analyze`), `agents_router.py` (`draft_process_tags`, `draft_bpmn_edits`, `apply_bpmn_edit`), and `process_model_router.py` (`seed_from_baseline`) reject `custom-*` stream IDs or ignore per-stream `sourceIndustry` when seeding copied-vertical templates.
2. **Client-renamed and custom Enterprise Functions from Step 1 are ignored in Step 2**:
   - `FunctionTagPanel`, `BpmnTaskList`, `SystemCoverageMatrix`, `ProcessWorkspace`, and `ProcessModelWorkspace` read the static `FUNCTION_UNITS` / `FUNCTION_UNIT_MAP` catalog instead of `engagement.enterpriseFunctions`.
   - `process_model_router.py` (`create_actor`) rejects `custom-*` enterprise function IDs with `400`, preventing actors/methods in Steps view from using custom functions created in Step 1.
3. **No auto-derived Participating Functions summary**:
   - Step 1 deliberately eliminated upfront Lead Function and Participating Functions fields on custom processes, committing to derive participating functions automatically from step tags in Step 2. Step 2 currently does not compute or surface this live breakdown (nor distinguish tagged functions vs untagged steps vs empty processes).
4. **Overloaded Step 2 layout & visual inconsistency**:
   - `ProcessWorkspace` renders competing `"Ontology"` / `"Process model (steps)"` top-bar links alongside `WizardFooter`, dumps 6 full panels vertically in a single right column (`BpmnEditProposalsPanel`, `FunctionTagPanel`, `SystemTagPanel`, `ObjectivesContextPanel`, `Filter steps + BpmnTaskList`, `CommentThread`), renders `ObjectivesContextPanel` prematurely (belongs to Step 4 Target State), and prints raw `<p>{saveMessage}</p>` instead of `StatusBanner`.
   - Step 2 components (`process-model-workspace`, `bpmn-edit-proposals-panel`, `system-coverage-matrix`, `function-tag-panel`, `system-tag-panel`, `gap-suggestions-drawer`) hardcode Tailwind hue utilities (`amber-*`, `emerald-*`, `red-*`, `violet-*`) that bypass `apps/web/app/globals.css` theme tokens.

## Approach

### 1. Pure Step 2 Current Flow Model (`apps/web/lib/process/current-flow-model.ts`)
- Centralize pure, unit-tested helpers (`one-catalog` / `single-source-of-truth`):
  - `isCustomStreamId(id: string): boolean` and `parseProcessStreamId(id: string): string | null` (accepts canonical `VALUE_STREAM_ORDER` IDs and `^custom-[a-z0-9][a-z0-9-]{1,47}$`).
  - `resolveStreamDisplay(streamId: string, engagementStreams?: ValueStream[], config?: ValueStreamConfig[])`: returns `{ id, label, shortLabel, origin, sourceIndustry, provenanceLabel }` (uses client label when present, falls back to `VALUE_STREAM_META`, formats `"Copied template · from <Vertical>"` or `"Custom process · Created from scratch"`).
  - `deriveParticipatingFunctions(items: Array<{ functionUnit?: string | null }>, enterpriseFunctions: EnterpriseFunction[])`: returns `{ totalSteps, taggedSteps, untaggedSteps, participating: Array<{ fn: EnterpriseFunction; stepCount: number }>, unknownIds: string[] }` — explicitly separating empty (`totalSteps === 0`), untagged (`untaggedSteps > 0`), and participating functions (`ambiguous-signals`).
  - `resolveFunctionMeta(functionId: string | null | undefined, enterpriseFunctions: EnterpriseFunction[])`: resolves client-renamed label, standard reference label, and CSS dot class (`dotClassForToken`) for both standard and `custom-*` function IDs.

### 2. Route, Shell & Process Switcher Alignment
- `apps/web/app/engagements/[id]/streams/[streamId]/process/page.tsx`:
  - Accept canonical and `custom-*` stream IDs via `parseProcessStreamId(streamId)` matched against `engagement.valueStreams` (404 if not in engagement).
  - Pass `currentStep="current-flow"`, `enterpriseFunctions={engagement.enterpriseFunctions}`, `loadedStream={stream.type}`, active `stream` metadata (`label`, `origin`, `sourceIndustry`), and all enabled/loaded streams into `AppShell` and `ProcessUnifiedWorkspace`.
- `apps/web/components/streams/stream-tabs.tsx`:
  - Support `ValueStream[]` (canonical + `custom-*`) with client labels and subtle provenance tag (`Copied` / `Custom`), remaining backward-compatible with `loadedStreams: string[]` callers.
- `apps/web/lib/types/index.ts` & `apps/web/lib/services/process-service.ts` & `apps/web/lib/mock/process-store.ts`:
  - Widen process/task `streamType` and `functionUnit` parameter types where needed (`string` / `FunctionalUnit | string`) so custom streams and custom enterprise function IDs flow cleanly without casts or `any`.
  - Fix `tasksForState` in `process-store.ts` so a blank custom BPMN with 0 `<bpmn:task>` elements returns `[]` instead of falling back to `getBaselineTasks` (`failure-is-not-a-result`).

### 3. Participating Functions Bar & Focused Current Flow Workspace
- **New `ParticipatingFunctionsBar`** (`apps/web/components/process/participating-functions-bar.tsx`):
  - Renders live auto-derived participating Enterprise Functions (colour dot via `--fn-*`, client-renamed label, step count), plus explicit untagged-step warning chip (`--status-warning-*`) when `untaggedSteps > 0`, or explicit empty hint when `totalSteps === 0`.
  - Updates immediately as steps are tagged in BPMN diagram view or added/edited in Steps view.
- **Refactored `ProcessUnifiedWorkspace`** (`apps/web/components/process/process-unified-workspace.tsx`):
  - Keeps `DenseSurfaceChrome` header (`dense-surfaces.test.ts` contract) with:
    - Process switcher (`StreamTabs`) across active Step 1 processes (native, copied, custom)
    - Provenance badge (`Native · <Vertical>`, `Copied template · from <Vertical>`, or `Custom process`) using `--wizard-copied-*` / semantic tokens
    - Segmented view switch: `Steps` | `BPMN diagram`
    - `ParticipatingFunctionsBar` reflecting the active view's live step tags
- **Focused `ProcessWorkspace` (BPMN diagram view)**:
  - Clean action bar: `Refresh steps from diagram` (when `showRefreshSteps`), `Draft tags with AI`, `Draft structure with AI`, `Save process`. Removes competing `"Ontology"` / `"Process model (steps)"` buttons (single bottom `WizardFooter` handles Step 2 → Step 3 progression).
  - Replaces raw `<p>{saveMessage}</p>` with unified `StatusBanner` (`info | success | warning | error` via `--status-*` tokens).
  - Replaces the 6-panel right stack with a focused **3-tab Inspector** (`Tag step`, `Steps (N)`, `Notes`):
    - `Tag step` (default): `FunctionTagPanel` (powered by `engagement.enterpriseFunctions` with client-renamed + custom functions) + `SystemTagPanel`.
    - `Steps`: function filter + `BpmnTaskList` (powered by `enterpriseFunctions`) + `BpmnEditProposalsPanel` (auto-switches to `Steps` tab and badges pending count when AI structure proposals arrive).
    - `Notes`: `CommentThread` for selected step/stream.
  - Removes premature `ObjectivesContextPanel` from Step 2 (objectives belong to Step 4 Target State).
  - Makes `GapSuggestionsDrawer` collapsible (matching `SystemCoverageMatrix`) so the BPMN canvas stays visually dominant on 1024px–1440px laptop screens.
  - Preserves all mutation error handling (`nested-honesty.test.ts` invariants: `handleAcceptSuggestion`, `handleDismissSuggestion`, `handleSetSystems`, `handleAssignFunction`, `handleXmlChange` restoring `previousXml`) and calls `notifyWizardProgressChanged()` after successful saves.
- **Focused `ProcessModelWorkspace` (Steps & Data Flow view)**:
  - Uses `engagement.enterpriseFunctions` for step function badges and new-actor function picker.
  - Replaces raw `<p>` error/check blocks and hardcoded Tailwind hue classes (`amber-*`, `emerald-*`, `red-*`) with `StatusBanner` and `--status-*` CSS tokens.
  - Handles `origin === "custom"` gracefully: hides/disables `"Seed from baseline"` with plain explanation (`"Custom process — build steps here or switch to BPMN diagram"`).
  - Calls `notifyWizardProgressChanged()` after step/seed mutations.
- **CSS-Token Purity across ALL Step 2 Components**:
  - Replace all hardcoded Tailwind hues (`amber-*`, `emerald-*`, `red-*`, `violet-*`) in `process-unified-workspace.tsx`, `process-workspace.tsx`, `process-model-workspace.tsx`, `bpmn-edit-proposals-panel.tsx`, `system-coverage-matrix.tsx`, `function-tag-panel.tsx`, `system-tag-panel.tsx`, `bpmn-task-list.tsx`, `gap-suggestions-drawer.tsx`, `participating-functions-bar.tsx`, and `stream-tabs.tsx` with semantic `--status-*`, `--wizard-*`, `--fn-*`, and core theme tokens from `apps/web/app/globals.css`.

### 4. Backend Step 2 Alignment (`services/api/`)
- `services/api/process_model_router.py`:
  - Validate `stream_type` with `validate_stream_or_custom(stream_type)` across stream-scoped endpoints.
  - In `create_actor`: accept either a canonical `FUNCTION_UNIT_LIBRARY` unit OR a `custom-*` function ID declared on the engagement's `enterprise_functions` (rejecting unknown IDs with `400`).
  - In `seed_from_baseline`: inspect `engagement.value_streams_config` for `stream_type`; if `origin == "custom"` or `is_custom_stream_type(stream_type)`, return `400` with explicit message; if `origin == "copied"` with `sourceIndustry`, resolve baseline BPMN from `sourceIndustry`.
- `services/api/gaps_router.py`:
  - Switch `validate_stream(stream_type)` → `validate_stream_or_custom(stream_type)` and resolve `sourceIndustry` for copied streams in the LLM prompt context.
- `services/api/agents_router.py`:
  - Switch `validate_stream(stream_type)` → `validate_stream_or_custom(stream_type)` in `_run_draft_process_tags`, `draft_bpmn_edits`, and `apply_bpmn_edit`.
  - Allow engagement's custom `enterprise_functions` IDs when normalizing drafted tag suggestions.
- `services/api/process_router.py`:
  - Keep `validate_stream_or_custom`; convert route handlers to `async def` with `asyncio.to_thread` where touched (Pillar 7).

### 5. Step-by-Step Implementation Blueprint

1. **Backend updates (`services/api/`)**:
   - Update `process_model_router.py` (`validate_stream_or_custom`, custom enterprise function validation in `create_actor`, copied-vertical `sourceIndustry` & custom-stream guard in `seed_from_baseline`).
   - Update `gaps_router.py` and `agents_router.py` (`validate_stream_or_custom` on Step 2 process endpoints).
   - Add pure unit + Postgres integration tests in `services/api/tests/test_step2_current_flow.py`.
2. **Frontend Step 2 pure model & service alignment (`apps/web/lib/`)**:
   - Create `apps/web/lib/process/current-flow-model.ts` + `apps/web/lib/process/current-flow-model.test.ts`.
   - Widen `ValueStream.type`, `ProcessState.streamType`, `BpmnElementMeta.functionUnit`, `processService`, and `process-store.ts` (`tasksForState` empty-custom fix) cleanly with zero `any`.
3. **Frontend Step 2 components (`apps/web/components/`)**:
   - Create `apps/web/components/process/participating-functions-bar.tsx`.
   - Update `stream-tabs.tsx` for custom streams, client labels, and provenance tags.
   - Update `function-tag-panel.tsx`, `system-tag-panel.tsx`, `bpmn-task-list.tsx`, `bpmn-edit-proposals-panel.tsx`, `system-coverage-matrix.tsx`, and `gap-suggestions-drawer.tsx` to consume `enterpriseFunctions` and semantic CSS tokens (zero hardcoded Tailwind hues).
   - Refactor `process-workspace.tsx` (3-tab inspector, `StatusBanner`, collapsible drawers, no competing `"Ontology"` button or `ObjectivesContextPanel`, live participating-functions callback, `notifyWizardProgressChanged`).
   - Refactor `process-model-workspace.tsx` (`enterpriseFunctions`, `StatusBanner`, semantic CSS tokens, custom-origin handling, live participating-functions callback, `notifyWizardProgressChanged`).
   - Refactor `process-unified-workspace.tsx` (composes `DenseSurfaceChrome`, `StreamTabs`, provenance badge, view switch, `ParticipatingFunctionsBar`, and active workspace).
4. **Route & tests**:
   - Update `apps/web/app/engagements/[id]/streams/[streamId]/process/page.tsx` to accept custom streams and pass `enterpriseFunctions`, `currentStep="current-flow"`, and stream metadata.
   - Extend `shell-type.test.ts` to assert zero hardcoded hex/`oklch()`/Tailwind hue classes (including `violet-*`) across all Step 2 components.
   - Run all repo gates: `cd apps/web && npm test`, `npx eslint`, `npx tsc --noEmit`, `uv run ... pytest`, and `ruff check`.

## Pillars

- P1 applies — Design spec `.agent-rfc/designs/wizard-step2-current-flow.md` created and validated before modifying any source file.
- P2 applies — 5-step Ponytail analysis: (1) Inspected `process_router.py`, `process_model_router.py`, `gaps_router.py`, `agents_router.py`, `process-unified-workspace.tsx`, `process-workspace.tsx`, `process-model-workspace.tsx`, `bpmn/*`, `stream-tabs.tsx`, and queried `scripts/local_knowledge_graph.py`. (2) Reuses existing `bpmn-js`, `DenseSurfaceChrome`, `StatusBanner`, `WorkspaceLoadSwitch`, `FUNCTION_UNITS` / `dotClassForToken`, and `validate_stream_or_custom` — 0 new packages. (3) Minimal additive changes to existing Step 2 components and 4 backend routers. (4) Affects `/streams/[streamId]/process`, Step 2 components, and Step 2 API routes. (5) Preserves all existing `dense-surfaces.test.ts` and `nested-honesty.test.ts` contracts and keeps canonical 5 stream IDs fully compatible.
- P3 gap — PB-103. OTel span wiring is tracked repo-wide under PB-103.
- P4 applies — Unit tests in `apps/web/lib/process/current-flow-model.test.ts`, CSS-token purity assertions in `shell-type.test.ts`, and API tests in `services/api/tests/test_step2_current_flow.py` cover custom process routing, auto-derived participating functions, custom enterprise function tagging, copied-vertical seeding, and custom-stream guardrails. Existing tests stay green without weakening.
- P7 applies — Strict TypeScript (zero `any`, explicit return types, `"use client"` on interactive components); Pydantic V2 models and async-safe FastAPI handlers (`asyncio.to_thread` on updated sync DB work).
- P8 gap — PB-103. No telemetry exporter or span wiring is added in this slice; tracked under PB-103.
- P9 n/a — No multi-agent orchestration framework changes.
- P10 n/a — Existing LLM calls in `gaps_router.py` / `agents_router.py` continue routing through `services/api/llm.py` untouched; no new LLM routes added.
- P11 applies — Custom process names, element labels, and custom function labels are treated strictly as data (escaped in XML/React, validated by regex/Pydantic on API); never interpolated into SPARQL/SQL/shell.
- P12 applies — No secrets or credentials added, logged, or read.
- P13 applies — No test or gate weakened. `create_actor` still rejects unknown function IDs (`400`); `seed_from_baseline` fails explicitly (`400`) on custom streams rather than silently succeeding with 0 steps; any unrun Postgres integration tests due to stopped local Docker are explicitly declared as an infra gap.
- P14 applies — Existing pinned tests (`dense-surfaces.test.ts`, `nested-honesty.test.ts`, `shell-type.test.ts`) are respected and extended in the same diff to cover Step 2 token purity.
- P15 applies — `ParticipatingFunctionsBar` explicitly separates 0 steps (empty), untagged steps (`N untagged`), and participating functions (`Client Label · N`); `tasksForState` returns `[]` for empty custom BPMN instead of silently substituting baseline tasks; `StatusBanner` separates `info`, `success`, `warning`, and `error`.
- P16 applies — Failed BPMN XML saves restore `previousXml` and surface an explicit `StatusBanner` error; failed tag/system/step/seed mutations keep prior state intact and show actionable error text without wiping UI state.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — `current-flow-model.ts` is the single home for stream display metadata, provenance text, and auto-derived participating functions; `engagement.enterpriseFunctions` is the single source of function labels in Step 2.
- `no-redundant-artifacts` — Removes competing `"Ontology"` / `"Process model (steps)"` top-bar buttons and premature `ObjectivesContextPanel` from Step 2.
- `consistent-auth-gates` — All Step 2 mutating routes preserve `ConsultantDep` / `require_consultant` / `require_edit_element` gates identically for canonical and custom streams.
- `validate-on-the-receiving-side` — Backend validates `custom-*` stream slugs (`validate_stream_or_custom`) and verifies custom function IDs against `engagement.enterprise_functions` before accepting actor creation.
- `intuitive-journey` — Step 2 focuses on one decision (capture and tag Current Flow end-to-end) with a 3-tab inspector, collapsible secondary trays, live auto-derived participating functions bar, and single bottom `WizardFooter`.
- `failure-is-not-a-result` — Empty custom processes show explicit empty state (`0 steps`), never fabricated baseline tasks; auth/load errors stay distinct via `WorkspaceLoadSwitch`.
- `no-double-submit` — All Step 2 write actions (`Save process`, `Draft tags with AI`, `Draft structure with AI`, `Apply & check`, `Seed from baseline`, `Add step`, `Create method`) disable while in flight.
- `keyboard-and-screen-reader-operable` — 3-tab inspector uses proper `role="tablist"` / `role="tab"` / `aria-selected`, collapsible drawers expose `aria-expanded`, icon-only controls carry `aria-label`, and `StatusBanner` exposes `role="status"` / `role="alert"`.
- `works-at-real-viewport-sizes` — Collapsible secondary trays and tabbed 340px inspector prevent right-column overflow and keep the BPMN canvas usable on 1024px–1440px laptop screens.
- `matches-the-existing-component-language` — Reuses `DenseSurfaceChrome`, `StatusBanner`, `Badge`, `Button`, `Select`, and CSS variables (`--status-*`, `--wizard-*`, `--fn-*`) with zero raw hex/`oklch()`/Tailwind hue literals.
- `ambiguous-signals` — Participating functions bar distinguishes 0 steps, untagged steps, and tagged participating functions; `StatusBanner` distinguishes `info`, `success`, `warning`, and `error`.
- `test-the-contract` — Unit tests verify pure derivation & custom-stream parsing, static tests verify CSS-token purity & `nested-honesty`/`dense-surfaces` contracts, and API tests verify custom-stream & custom-function endpoints.
