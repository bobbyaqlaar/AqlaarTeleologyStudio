---
status: active
scope:
  - apps/web/app/**
  - apps/web/components/**
  - apps/web/lib/**
  - apps/web/e2e/**
  - services/api/db_models.py
  - services/api/engagements_router.py
  - services/api/process_router.py
  - services/api/profiles.py
  - services/api/fuseki_client.py
  - services/api/stream_ids.py
  - services/api/audit.py
  - services/api/migrations/versions/**
  - services/api/tests/test_engagement_config.py
  - services/api/tests/test_step1_scope_directory.py
---
# Consultant Discovery Wizard — Shell, Settings/Governance Surface, Hygiene & Step 1 (Scope & Enterprise Directory)

Locked Step 0 architecture blueprint (owner-approved). Covers the zero-sidebar 7-step wizard chrome, Step 1 (Scope & Enterprise Directory), quiet Settings/Governance surface, and cross-cutting UI hygiene cleanups.

## Problem

1. **Navigation fragmentation and clutter**: `AppShell` renders a persistent 12-item `AppSidebar` (`Journey` + `More`) alongside a 5-step `EngagementStepper`, causing duplicate navigation, stale active states (`PB-053`), and non-linear jumps. `/engagements/[id]` (Overview) stacks `EngagementConfigPanel`, `AgentSchedulePanel`, `EngagementExportsCard`, toolkit cards, and an inline `FunctionUnitLegend` on one screen.
2. **Step 1 cannot express real client scope**: `/engagements/[id]/streams` shows 5 fixed stream cards with fabricated counts (`BASELINE_TEMPLATES`, `PB-057`) and manual per-card "Load baseline" buttons. Consultants cannot:
   - view or borrow process templates across verticals with explicit provenance (`Copied template · from <Vertical>`),
   - create a blank custom process from scratch (name only, without forcing lead/participating functions upfront),
   - rename standard enterprise functions to client terminology, add custom functions, or delete unused functions.
3. **Demo chrome and visual noise on product screens**:
   - Dev `"Simulate preview error"` checkbox sits on `connectors-workspace.tsx` (`PB-057`).
   - Hardcoded demo names (`"Alex Morgan"`, `"Jordan Lee"`) leak into comments, workshop captures, default sessions, engagement creation, and API audit fallbacks.
   - Six identical inline `FunctionUnitLegend` cards repeat across list, overview, streams, process, ontology, and teleology screens.
   - Status/error/success feedback uses ad-hoc `<p className="text-sm text-destructive">`, raw strings, and separate banner components.
4. **Backend contract gaps blocking Step 1 persistence**:
   - `PATCH /api/v1/engagements/{id}/config` rejects custom function IDs, has no per-engagement client label mapping for functions, does not support changing `industry`, and stores no process `origin` (`native | copied | custom`) or `sourceIndustry`.
   - `process_router.py` and `stream_ids.py` hard-reject non-canonical `stream_type` values and always resolve baselines from `engagement.industry` rather than per-stream `sourceIndustry`.

## Approach

### 1. Zero-Sidebar 7-Step Wizard Chrome (`apps/web/components/shell/`, `apps/web/lib/constants/navigation.ts`)

- **Remove `AppSidebar`**: Delete `apps/web/components/shell/app-sidebar.tsx` and remove sidebar rendering from `AppShell`. Wordmark link (`/engagements`) moves to the left of `AppHeader`.
- **7-Step Linear `WORKFLOW_STEPS` (`WizardStep`)** in `apps/web/lib/constants/navigation.ts` (single source of truth for step order, labels, numbers, and routes):
  1. `scope` — `Scope & Directory` → `/engagements/[id]/streams`
  2. `current-flow` — `Current Flow` → `/engagements/[id]/streams/[stream]/process`
  3. `data-model` — `Data Model & Graph` → `/engagements/[id]/streams/[stream]/ontology`
  4. `target-state` — `Target State` → `/engagements/[id]/teleology`
  5. `gap-analysis` — `Gap Analysis` → `/engagements/[id]/alignment`
  6. `initiatives` — `Initiatives` → `/engagements/[id]/initiatives`
  7. `handoff` — `Sign-Off & Handoff` → `/engagements/[id]/review`
- **`AppHeader` consolidation**:
  - Left: OTS wordmark (`/engagements`), non-duplicating breadcrumbs, `h1` with `font-heading`.
  - Right: `FunctionDirectoryPopover` (1 header popover replacing all 6 inline `FunctionUnitLegend` cards, built with existing `@radix-ui/react-dropdown-menu` — zero new packages), subtle Settings/Governance icon link (`/engagements/[id]/settings`, `aria-label="Engagement settings and governance"`), `RoleSwitcher`, `ThemeToggle`.
  - Below top bar (inside engagement): horizontal 7-step `EngagementStepper` backed by `GET /api/v1/engagements/{id}/progress`, refreshing on client writes via a lightweight custom event / callback (`PB-071` mitigation for Step 1).
- **Single bottom Back / Continue CTA (`WizardFooter`)**:
  - Rendered by `AppShell` when `wizardFooter` props are supplied (and defaulting to canonical prev/next `WORKFLOW_STEPS` navigation when `currentStep` is set).
  - Sticky bottom bar with `Back` (hidden on Step 1) and single primary `Continue` CTA (`Continue to Current Flow →` on Step 1, disabled with inline explanation when Step 1 has 0 active processes or unsaved validation errors).
  - One primary decision per screen; removes duplicate header "Continue to streams" / secondary card CTAs.

### 2. Quiet Settings / Governance Surface & Slim Overview

- **New route `/engagements/[id]/settings`** (`apps/web/app/engagements/[id]/settings/page.tsx` + `apps/web/components/settings/settings-governance-workspace.tsx`):
  - Hosts operational/governance surfaces moved off Overview:
    - **Engagement Configuration** (`EngagementConfigPanel` — advanced stream enable/archive & raw config view).
    - **Agent Schedules** (`AgentSchedulePanel`).
    - **Enterprise Connectors** (link/summary card to `/engagements/[id]/connectors`, keeping existing route intact).
    - **Exports** (`EngagementExportsCard`).
    - **Audit Trail** (link/summary card to `/engagements/[id]/audit`, keeping existing route intact).
  - Does not appear in the 7-step wizard stepper; reachable via the quiet Settings icon in `AppHeader`.
- **Overview (`/engagements/[id]/page.tsx`)**:
  - Stripped of `EngagementConfigPanel`, `AgentSchedulePanel`, `EngagementExportsCard`, and inline `FunctionUnitLegend`.
  - Displays a focused engagement summary (client, vertical, active process count, status) and a single CTA entering Step 1 (`/engagements/[id]/streams`) or resuming the current step.

### 3. Step 1 — Scope & Enterprise Directory (`apps/web/app/engagements/[id]/streams/page.tsx`, `apps/web/components/scope/`)

Step 1 is organized into two clear, sequential sections on one focused screen (with zero fabricated counts):

#### Section A: Open Vertical × Process Matrix (Option B) + "+ Create from scratch"
- **Data source**: Fetches available verticals and process templates from `GET /api/v1/profiles` and `GET /api/v1/ontology/baselines` (one catalog, no hardcoded vertical list beyond display-label fallback in `industries.ts`).
- **Column 1 pinned**: Customer's selected vertical (`engagement.industry`) is pinned as sticky Column 1 (`bg-primary/5` token highlight, `"Customer vertical"` badge). Changing the customer vertical selector:
  - If no copied or custom overrides exist, immediately switches `industry` and auto-loads native templates for that vertical.
  - If copied templates or custom processes exist, opens an explicit confirmation dialog (`irreversible-needs-confirmation`) offering to replace with the new vertical's native processes or keep custom/copied selections.
- **Matrix rows & radio invariant**:
  - Rows = canonical process families (`O2C`, `P2P`, `C2M`, `H2R`, `T2R`).
  - Columns = Customer Vertical (Column 1, pinned) + other available verticals (horizontally scrollable table container with responsive min-widths and keyboard arrow/tab support).
  - **Max 1 template per process family row**: Clicking any vertical cell in a row selects that vertical's template for that process family and deselects any previously selected vertical in the same row. A row-level Include/Exclude toggle lets the consultant exclude an entire family (disabled when only 1 active process remains, preserving `>= 1` active process invariant).
  - **Explicit cross-vertical provenance**: When a row selects a vertical `sourceIndustry !== engagement.industry`, the row displays a prominent semantic badge: `"Copied template · from <Vertical Label>"` (`origin: "copied"`). Selecting from Column 1 marks `origin: "native"` (no copied badge).
  - **Auto-load native processes**: Creating an engagement or selecting/changing a vertical auto-loads native templates (`baselineLoaded: true` + baseline BPMN seeded/linked) without requiring manual per-card "Load baseline" clicks.
- **`+ Create from scratch` (Blank Custom Process)**:
  - Inline dialog/row creator taking **process name only** — **NO lead function field, NO upfront participating functions field**.
  - Generates a unique validated slug `custom-<slug>` (`origin: "custom"`, `sourceIndustry: null`, `baselineLoaded: true`).
  - Appended beneath the matrix in a "Custom processes" list with rename and remove controls (removing a custom process with existing steps requires confirmation).
  - Displays note: *"Participating functions are derived automatically from step tags in Step 2 (Current Flow)."*

#### Section B: Enterprise Functions Directory
- Seeded from the active vertical's standard functions (`engagement.enterpriseFunctions`, falling back to `engagement.functionUnits` mapped through `FUNCTION_UNIT_MAP`).
- Supported consultant operations (read-only for stakeholders, gated by `canEditAll` and backend `require_consultant`):
  1. **Map / rename standard functions**: Inline editable client label alongside the standard reference name (e.g. `Customer Care` → `Member Experience`), preserving canonical `id` and CSS token (`--fn-*`).
  2. **Add custom function**: Input for client function name; generates `id: "custom-<slug>"`, `isCustom: true`, `standardId: null`, and assigns a deterministic existing CSS palette token (`--fn-*`) so zero raw hex/oklch values are introduced.
  3. **Delete unused functions**:
     - Backend computes live reference count per function across `ProcessStateRow.element_meta`, `TeleologyRowDB.function_unit`, `EngagementRow.participants`, and `ActorRow.function_unit` and returns `usageCount` on `GET /api/v1/engagements/{id}`.
     - Functions with `usageCount > 0` show `"In use (N)"` and disable Delete with an accessible explanation (and backend refuses deletion with `409 Conflict` naming the referencing artefact types — `declared-vs-enforced` + `validate-on-the-receiving-side`).
     - Functions with `usageCount === 0` prompt an explicit confirmation dialog before removal (`irreversible-needs-confirmation`), preventing deletion of the last remaining function (`>= 1` invariant).

### 4. CSS-Configurable Theme Tokens, Unified `StatusBanner` & Cross-Cutting Hygiene

- **CSS-configurable colours & typography (`apps/web/app/globals.css`)**:
  - All visual styling (colour palette, surface elevations, status tones, wizard pinned/copied highlights, radii, and font families) stays 100% configurable from the `/* === GUI knobs === */` block in `apps/web/app/globals.css` (`:root` + `.dark`) and `@theme inline` mappings.
  - Preserve existing `--gui-forest`, `--gui-gold`, `--gui-paper`, `--gui-ink`, `--radius`, `--font-heading: var(--font-heading-family)`, and `--fn-*` tokens (keeping `gui-knobs.test.ts` green).
  - Add configurable CSS knobs in `globals.css`:
    - Typography knobs: `--gui-font-sans`, `--gui-font-mono`, and `--font-heading-family` override comment/hook so swapping fonts requires editing CSS only.
    - Semantic status tokens (`:root` + `.dark`, mapped in `@theme inline`): `--status-info*`, `--status-success*`, `--status-warning*`, `--status-error*` (surface, border, foreground).
    - Wizard matrix tokens: `--wizard-pinned-surface` (sticky Column 1 customer vertical) and `--wizard-copied-surface` / `--wizard-copied-foreground` / `--wizard-copied-border` (`"Copied template · from <Vertical>"` tag).
  - **Strict component rule**: Zero raw hex, `rgb()`, `oklch()`, hardcoded font stacks, or hardcoded Tailwind hue classes (`amber-*`, `emerald-*`, `blue-*`, `red-*`, `green-*`, `slate-*`, `gray-*`) in any new or modified component. Enforced by unit test.
- **`StatusBanner` (`apps/web/components/shared/status-banner.tsx`)**:
  - Variants: `"info" | "success" | "warning" | "error"` styled exclusively via `--status-*` CSS tokens.
  - Uses `role="alert"` + `aria-live="assertive"` for `"error"`, `role="status"` + `aria-live="polite"` for `"info" | "success" | "warning"`.
  - Supports optional `title`, `message`, `action` (link or button), and `onDismiss` (with `aria-label="Dismiss message"`).
  - Adopted by Step 1 workspace, `SettingsGovernanceWorkspace`, `EngagementConfigPanel`, `ConnectorsWorkspace`, and `AgentTriggerBanner` (refactored to compose `StatusBanner`).
- **Remove `"Simulate preview error"`**: Remove checkbox UI, `simulateError` state, and query-param plumbing from `apps/web/components/connectors/connectors-workspace.tsx`.
- **Remove hardcoded demo names**:
  - Replace `"Alex Morgan"` / `"Jordan Lee"` in `apps/web/components/comments/comment-thread.tsx`, `apps/web/components/workshop/workshop-workspace.tsx`, `apps/web/lib/context/role-context.tsx`, `apps/web/lib/auth/session.ts`, `services/api/engagements_router.py`, and `services/api/audit.py`.
  - Authenticated SSO session always supplies `session.name` / JWT claims.
  - When `AUTH_MODE !== "required"` and no SSO session exists, fallback uses neutral role labels (`"Consultant"` / `"Stakeholder"`, `user-consultant` / `user-stakeholder`) — never fictional personal names.
  - E2E tests that test Keycloak login (`sso-login.spec.ts`, `sso-required.spec.ts`) or explicit `X-OTS-User-Name` headers (`p0-scope-gates.spec.ts`, `reality-scoped-edit.spec.ts`) continue passing because those names come from Keycloak fixtures / explicit test headers, not hardcoded UI fallbacks.
- **Replace 6 inline `FunctionUnitLegend` cards**:
  - Remove `<FunctionUnitLegend ... />` from `app/engagements/page.tsx`, `app/engagements/[id]/page.tsx`, `app/engagements/[id]/streams/page.tsx`, `components/process/process-workspace.tsx`, `components/ontology/ontology-workspace.tsx`, and `components/teleology/teleology-workspace.tsx`.
  - Replace with 1 `FunctionDirectoryPopover` in `AppHeader` displaying the active engagement's `enterpriseFunctions` (with client-renamed labels and standard-name subtext when renamed). Delete unused `function-unit-legend.tsx` if zero callers remain (`no-redundant-artifacts`).

### 5. Backend API & Persistence Changes (`services/api/`)

- **Alembic migration** (down revision `f2b7c9d1e3a4`):
  - Add `enterprise_functions` JSONB column (default `'[]'::jsonb`, nullable=False) to `engagements` table (`EngagementRow`).
- **`EngagementRow` & `engagements_router.py`**:
  - `EnterpriseFunctionModel(BaseModel)`: `id: str`, `label: str`, `standard_id: str | None = Field(alias="standardId")`, `is_custom: bool = Field(alias="isCustom")`, `token: str`, `usage_count: int = Field(default=0, alias="usageCount")` (computed on read, ignored on write).
  - `ValueStreamConfigModel` & `ValueStreamModel` gain additive optional fields:
    - `origin: Literal["native", "copied", "custom"] = "native"`
    - `source_industry: str | None = Field(default=None, alias="sourceIndustry")`
  - `UpdateEngagementConfigRequest` gains additive optional fields:
    - `industry: str | None = None` (validated against available profiles/baselines; updates `row.industry`).
    - `enterprise_functions: list[EnterpriseFunctionInput] | None = Field(default=None, alias="enterpriseFunctions")` (validates unique IDs, non-empty trimmed labels, valid standard IDs or `custom-[a-z0-9-]+` slugs, valid token keys, and blocks deleting any function with `usage_count > 0` via `409 Conflict`).
    - `auto_load_templates: bool = Field(default=False, alias="autoLoadTemplates")` — when true, marks enabled native/copied/custom streams `baseline_loaded = True` and updates `baseline_id` (`baseline-<sourceIndustry>-<type>` or `custom-<type>`) atomically inside the same transaction.
  - **Backward compatibility**: Legacy `PATCH /config` callers sending only `{functionUnits, valueStreams}` keep exact existing behavior (including rejecting unknown IDs in `functionUnits` with `422` when `enterpriseFunctions` is omitted).
  - `create_engagement`: auto-loads native profile streams (`baseline_loaded=True`), seeds `enterprise_functions` from profile, and uses `actor.name` / `actor.id` for the initial participant instead of hardcoded `"Alex Morgan"`.
  - `get_progress`: returns 7-step progress booleans (`scope`, `currentFlow`, `dataModel`, `targetState`, `gapAnalysis`, `initiatives`, `handoff`) alongside legacy aliases (`streams`, `process`, `ontology`, `teleology`, `connectors`, `review`) during migration so no existing Step 2–7 caller breaks (`two-owners-two-cadences`).
  - All newly added/refactored route handlers use Pydantic V2 models and `async def` with `asyncio.to_thread` for sync SQLModel work (Pillar 7).
- **`stream_ids.py` & `process_router.py`**:
  - Add `is_custom_stream_type(stream_type: str) -> bool` (`^custom-[a-z0-9][a-z0-9-]{1,47}$`) and `validate_stream_or_custom(stream_type: str)`.
  - In `process_router.py` `_ensure_state()`:
    - Look up the engagement's `value_streams_config` entry for `stream_type`.
    - If `origin == "custom"`: seed a valid minimal empty BPMN 2.0 XML (`<bpmn:definitions>...<bpmn:process>...<bpmn:startEvent/>...</bpmn:process>...</bpmn:definitions>`) — no baseline file needed.
    - If `origin == "copied"` and `sourceIndustry`: load baseline BPMN from `fuseki.baseline_path(stream_type, source_industry)` instead of `engagement.industry`.
    - If `origin == "native"`: load from `engagement.industry` (existing behavior).

### 6. Step-by-Step Implementation Blueprint

1. **Backend schema & validation**:
   - Add Alembic migration for `engagements.enterprise_functions` JSONB column; update `services/api/db_models.py`.
   - Extend `services/api/stream_ids.py` with `is_custom_stream_type` and `validate_stream_or_custom`.
   - Update `services/api/engagements_router.py`: `EnterpriseFunctionModel`, extended `ValueStreamConfigModel`/`ValueStreamModel` (`origin`, `sourceIndustry`), function usage-count check + 409 guard on delete, vertical switch + `autoLoadTemplates`, remove `"Alex Morgan"` hardcode, 7-step + legacy `EngagementProgressModel`, `async def` + `asyncio.to_thread` on updated handlers.
   - Update `services/api/process_router.py`: resolve `sourceIndustry` for copied templates and minimal blank BPMN XML for `origin == "custom"`.
   - Update `services/api/audit.py`: remove `"Alex Morgan"` default fallback in favor of `"Consultant"` / `"Stakeholder"`.
   - Add API unit/integration tests in `services/api/tests/test_step1_scope_directory.py` and keep `test_engagement_config.py` green.
2. **Frontend CSS tokens, types, constants & shared UI primitives**:
   - Extend `apps/web/app/globals.css` (`:root` + `.dark` + `@theme inline`) with CSS-configurable typography knobs (`--gui-font-sans`, `--gui-font-mono`), `--status-{info,success,warning,error}-*` tokens, and `--wizard-{pinned,copied}-*` tokens while preserving all `gui-knobs.test.ts` invariants.
   - Update `apps/web/lib/types/index.ts` (`WizardStep`, `ProcessOrigin`, `EnterpriseFunction`, extended `ValueStream`, `ValueStreamConfig`, `Engagement`, `EngagementProgress`, `UpdateEngagementConfigInput`).
   - Update `apps/web/lib/constants/navigation.ts` (7-step `WORKFLOW_STEPS`, `wizardStepHref`, `adjacentWizardSteps`, remove sidebar `ENGAGEMENT_NAV`).
   - Create `apps/web/components/shared/status-banner.tsx` and refactor `agent-trigger-banner.tsx` to wrap it.
   - Create `apps/web/components/shell/function-directory-popover.tsx` and `apps/web/components/shell/wizard-footer.tsx`.
3. **Zero-sidebar shell & hygiene cleanups**:
   - Update `apps/web/components/shell/app-header.tsx` and `apps/web/components/shell/app-shell.tsx`; delete `apps/web/components/shell/app-sidebar.tsx`.
   - Remove all 6 inline `<FunctionUnitLegend />` placements and delete `function-unit-legend.tsx`.
   - Remove `"Simulate preview error"` checkbox and state from `connectors-workspace.tsx`.
   - Remove hardcoded `"Alex Morgan"` / `"Jordan Lee"` from `comment-thread.tsx`, `workshop-workspace.tsx`, `role-context.tsx`, `session.ts`.
4. **Settings/Governance surface & slim Overview**:
   - Create `apps/web/app/engagements/[id]/settings/page.tsx` and `apps/web/components/settings/settings-governance-workspace.tsx`.
   - Slim `apps/web/app/engagements/[id]/page.tsx` (Overview) to remove `EngagementConfigPanel`, `AgentSchedulePanel`, `EngagementExportsCard`, and inline legend.
5. **Step 1 — Scope & Enterprise Directory UI**:
   - Create `apps/web/lib/api/profiles-service.ts` (typed client for `GET /api/v1/profiles`).
   - Create `apps/web/components/scope/vertical-process-matrix.tsx` (Column 1 pinned vertical, radio per process family row, `"Copied template · from <Vertical>"` tag, vertical switcher with confirmation, `"+ Create from scratch"` name-only custom process modal/row).
   - Create `apps/web/components/scope/enterprise-functions-directory.tsx` (inline rename to client terminology, add custom function, delete unused with confirmation + disabled/explained state when in use).
   - Create `apps/web/components/scope/scope-directory-workspace.tsx` composing Section A + Section B + `StatusBanner` + save state + `WizardFooter` gating (`Continue to Current Flow →`).
   - Update `apps/web/app/engagements/[id]/streams/page.tsx` to render `ScopeDirectoryWorkspace` inside the zero-sidebar wizard shell and remove unused `stream-grid.tsx` if zero callers remain.
6. **Tests & Gate Verification**:
   - Update existing shell/nav tests (`nav-ia.test.ts`, `nav-truth.test.ts`, `demo-chrome.test.ts`, `shell-type.test.ts`, `honest-load.test.ts`) to assert the new zero-sidebar 7-step wizard architecture (never weaken assertions — test positive behavior & invariants).
   - Add unit tests for Step 1 matrix invariants (max 1 per row, copied tag rule, custom process has no lead/participating functions, function rename/add/delete-in-use guard) and `StatusBanner` semantics.
   - Run full repo gates: `cd apps/web && npm test`, `cd apps/web && npm run build`, and `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests`.

### 7. Explicitly Deferred (with Triggers)

| Deferred item | Picked up in |
|---------------|--------------|
| Step 2 redesign: Current Flow step-level tagging + auto-derived process participating functions | Step 2 slice (`wizard-step2-current-flow`) |
| Step 3 redesign: Plain-English Data Model/Ontology & Knowledge Graph with collapsed "Technical details" | Step 3 slice (`wizard-step3-data-model-graph`) |
| Step 4 redesign: Target State measurable outcomes & SLAs (`PB-090`) | Step 4 slice (`wizard-step4-target-state`) |
| Step 5 redesign: Side-by-side Reality vs Target prioritized Gap Analysis | Step 5 slice (`wizard-step5-gap-analysis`) |
| Step 6 redesign: Deterministic-first Transformation Initiatives | Step 6 slice (`wizard-step6-initiatives`) |
| Step 7 redesign: Sign-Off & AgentSmith Phase 2 Handoff package export | Step 7 slice (`wizard-step7-handoff`) |
| Per-engagement access control & participant management (`PB-047`, `PB-048`) | Auth/access slice |

## Pillars

- P1 applies — This design (`.agent-rfc/designs/wizard-step1-scope-directory.md`) with full scope and step-by-step blueprint is drafted via `agentsmith design new` and reviewed by the owner before any source file is modified.
- P2 applies — 5-step Ponytail analysis completed: (1) Searched `apps/web` and `services/api` + queried `scripts/local_knowledge_graph.py`; reuses existing `profiles_router.py` (`/api/v1/profiles`), `ontology_router.py` (`/api/v1/ontology/baselines`), `EngagementRow` JSONB config, `@radix-ui/react-dropdown-menu`, `@radix-ui/react-dialog`, and `--fn-*` CSS tokens. (2) No external library needed — native React + existing Radix/Tailwind primitives cover popover, dialogs, sticky matrix table, and banners. (3) Minimal additive schema (1 JSONB column `enterprise_functions`, optional fields on existing `value_streams_config` JSONB). (4) Affects `AppShell`/`AppHeader`, Overview, Step 1 (`streams/page.tsx`), new `/settings`, `connectors-workspace`, `engagements_router`, `process_router`, `stream_ids`, and 5 shell/nav unit tests. (5) Downstream consumers of `Engagement.functionUnits`, `Engagement.valueStreams`, and `EngagementProgress` remain backward-compatible via preserved legacy fields. Adds 0 new packages.
- P3 gap — PB-103. OTS API and web routes do not yet wire OpenTelemetry span emission; tracked repo-wide under PB-103.
- P4 applies — New API integration tests (`services/api/tests/test_step1_scope_directory.py`) prove vertical switch + auto-load, max-1-per-row matrix persistence, copied-template BPMN resolution, blank custom process seeding, function rename/add, and 409 delete-in-use guard; new web unit tests prove matrix radio semantics, copied-vertical tag derivation, zero-sidebar 7-step nav, header popover replacement, and absence of dev/demo chrome. Existing tests in `test_engagement_config.py` stay green without weakening.
- P7 applies — All new/modified FastAPI models use Pydantic V2 (`BaseModel`, `ConfigDict`); new/updated route handlers use `async def` with `asyncio.to_thread` around sync SQLModel calls. All TypeScript/React code uses strict types (no `any`), explicit return types on exports, and `"use client"` on interactive components.
- P8 gap — PB-103. No telemetry exporter or span wiring is added in this slice; tracked under PB-103.
- P9 n/a — No multi-agent workflow or LangGraph/Temporal/Celery orchestration is added or modified.
- P10 n/a — No LLM calls are added or modified on Step 1 or Settings paths.
- P11 applies — User-entered custom process names, client function labels, and vertical slugs are treated strictly as data: validated via Pydantic models and slug regexes, never interpolated into raw SQL, shell commands, or SPARQL strings; React escapes all rendered text.
- P12 applies — No credentials, API keys, or secrets are added, read, or logged. Existing OIDC/bearer auth headers (`authHeaders`) are reused untouched.
- P13 applies — No existing test, threshold, or auth check is weakened. Deleting an in-use enterprise function fails closed (`409 Conflict`); unknown bare `functionUnits` IDs without `enterpriseFunctions` still fail `422`. Steps 2–7 redesigns are explicitly split into named deferred slices rather than falsely claimed complete.
- P14 applies — Existing shell/nav tests (`nav-ia.test.ts`, `nav-truth.test.ts`, `demo-chrome.test.ts`, `shell-type.test.ts`, `honest-load.test.ts`) pin the old sidebar + 5-step stepper; they are updated in the same change to pin the zero-sidebar 7-step wizard contract, and E2E tests referencing `"Overview"` sidebar link are updated in the same diff.
- P15 applies — `StatusBanner` separates `info`, `success`, `warning`, and `error` states explicitly; matrix load failures render `LoadFailedState` / `AuthRequiredState` rather than an empty matrix; function `usageCount` distinguishes `0` (unused, deletable with confirmation) from `> 0` (in use, delete blocked) and never collapses load errors to `0`.
- P16 applies — If `PATCH /api/v1/engagements/{id}/config` or vertical-switch auto-load fails, the DB transaction rolls back completely, local draft state stays intact (never wiped or overwritten with partial state), and `StatusBanner` (`variant="error"`) surfaces the failure with a Retry action; if `GET /api/v1/profiles` fails while `engagement` loaded, Step 1 displays an explicit unavailable error banner with Retry rather than silently falling back to fake matrix columns.

## Deviations

none

## Dependencies

none

## Levers

- `no-redundant-artifacts` — Delete `app-sidebar.tsx`, `function-unit-legend.tsx`, unused `stream-grid.tsx` (once replaced by Step 1), and dead `"Simulate preview error"` code so no orphaned UI remains.
- `one-catalog` — `WORKFLOW_STEPS` in `lib/constants/navigation.ts` is the single definition of the 7 wizard steps; `GET /api/v1/profiles` + `GET /api/v1/ontology/baselines` is the single catalog of verticals and templates; `FUNCTION_UNITS` remains the single palette token catalog.
- `single-source-of-truth` — Client-renamed and custom Enterprise Functions live in `engagements.enterprise_functions` on the engagement record and feed both Step 1 and the header `FunctionDirectoryPopover` (no second hardcoded legend list).
- `consistent-auth-gates` — All mutating Step 1 config/scope endpoints enforce `require_consultant` / `ConsultantDep` identically to sibling routes and write `record_audit` events.
- `validate-on-the-receiving-side` — Backend validates `origin`, `sourceIndustry` against available baselines, `custom-*` slug format, unique process family rows (max 1 template per canonical family), unique function IDs, and live reference counts before deleting a function.
- `out-of-order-and-repeated` — `PATCH /config` with `autoLoadTemplates` is idempotent (re-saving identical scope produces identical rows without duplicate `ValueStreamRow`s) and disables Submit/Save/Continue while a write is in flight (`no-double-submit`).
- `intuitive-journey` — Zero-sidebar 7-step wizard with one decision per screen, single bottom Back/Continue CTA, quiet Settings/Governance surface off Overview, and zero dev/demo chrome (`PB-057`).
- `failure-is-not-a-result` — Matrix catalog unavailable, auth required, and empty custom-process list render distinct states (`AuthRequiredState`, `LoadFailedState` / error `StatusBanner`, and clear empty hint).
- `irreversible-needs-confirmation` — Switching customer vertical when copied/custom overrides exist, deleting an unused custom/standard function, and removing a custom process require explicit confirmation dialogs before firing.
- `no-double-submit` — Vertical switch, Save, Add custom process, Add/Delete function, and Continue buttons disable with loading indicator until the API responds.
- `keyboard-and-screen-reader-operable` — Matrix radio cells, header `FunctionDirectoryPopover`, Settings icon button, inline rename inputs, confirmation dialogs, and `StatusBanner` (`role="status"` / `role="alert"`) are fully keyboard-navigable with explicit `aria-label`s.
- `works-at-real-viewport-sizes` — Vertical × Process Matrix pins Column 1 (`sticky left-0`) inside an `overflow-x-auto` container so 1024px–1440px laptop viewports scroll other verticals cleanly without clipping or overlapping controls.
- `matches-the-existing-component-language` — Reuses existing `Card`, `Badge`, `Button`, `Input`, `Dialog`, `DropdownMenu`, `Select`, `--gui-*`, `--fn-*`, `--status-*`, and `--wizard-*` CSS custom properties in `globals.css`; zero raw hex, `oklch()`, hardcoded font stacks, or hardcoded Tailwind hue literals so colour scheme and fonts stay CSS-configurable (enforced by unit test).
- `declared-vs-enforced` — Function deletion checks live DB references server-side (`409 Conflict`) in addition to disabling Delete in UI; max-1-template-per-family row is enforced both in matrix UI radio logic and backend validation.
- `ambiguous-signals` — `origin: "native" | "copied" | "custom"` explicitly distinguishes native vertical templates, cross-vertical copied templates (`"Copied template · from <Vertical>"`), and blank custom processes; `usageCount` separates `0` from `>0` and load failures.
- `test-the-contract` — API tests assert persisted DB rows, `409`/`422` status codes, copied-vertical BPMN resolution, and blank custom BPMN seeding; web tests assert rendered/behavioral invariants rather than weak string checks.
- `backlog-discipline` — Steps 2–7 workspace redesigns and auth/RBAC items (`PB-047`, `PB-048`, `PB-103`) are explicitly listed in Deferred with named pickup slices.
- `run-the-gates-ci-lists` — Plan verifies all local/CI gates from `docs/review-levers.md` § Repo gates (`apps/web` unit + build, `services/api/tests` via `uv`).
