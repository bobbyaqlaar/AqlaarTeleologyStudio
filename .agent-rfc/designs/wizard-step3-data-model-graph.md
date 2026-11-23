---
status: active
scope:
  - apps/web/app/engagements/[id]/streams/**
  - apps/web/components/ontology/**
  - apps/web/components/streams/stream-tabs.tsx
  - apps/web/lib/**
  - services/api/ontology_router.py
  - services/api/agents_router.py
  - services/api/fuseki_client.py
  - services/api/tests/test_step3_data_model.py
  - services/api/tests/test_ontology_shacl.py
---
# Consultant Discovery Wizard — Step 3 (Data Model, Ontology & Knowledge Graph)

Locked Step 0 blueprint slice for Step 3 (`data-model`). Reworks the Ontology surface into a consultant-facing Data Model & Knowledge Graph: plain-English business concepts + relationship graph first; Fuseki status, OWL URIs, and SHACL RDF paths collapse under `"Technical details"`. Aligns custom/copied processes from Steps 1–2.

## Problem

1. **Developer/semantic-web chrome on product screen**: `"Loading ontology from Fuseki…"`, `"Fuseki online/degraded"`, raw `graph.graphUri` in toolbar, `"Class saved to Fuseki."`, and SHACL `Focus:` / `Path:` monospace URIs dominate `ontology-workspace.tsx` / `shacl-violations-panel.tsx`.
2. **Overloaded layout**: Stacked right-column panels (AI links, Thesaurus, BPMN links, Objectives, Goal links) + competing `"Continue to teleology"` header CTA beside `WizardFooter`. Premature teleology `ObjectivesContextPanel` belongs to Step 4.
3. **Custom / copied Step 1–2 processes break Step 3**: page uses `parseValueStreamId` (404 on `custom-*`); `ontology_router` / `fuseki_client.load_baseline` / `draft_ontology_links` reject non-canonical streams; copied-vertical baselines ignore `sourceIndustry`.
4. **Hardcoded Tailwind hues** (`amber-*`, `emerald-*`) bypass CSS theme tokens; status feedback is ad-hoc `<p>` not `StatusBanner`.
5. **Enterprise Functions from Step 1 ignored** in `OwlClassPanel` (static `FUNCTION_UNITS` only).

## Approach

### 1. Route & shell (`ontology/page.tsx`)
- Accept canonical + `custom-*` via `parseProcessStreamId`; match engagement streams.
- Pass `currentStep="data-model"`, `enterpriseFunctions`, stream displays, `streamOrigin`, industry/`sourceIndustry`.
- Breadcrumbs: Scope → Current Flow → Data Model (plain English).
- Title: `Data Model · <label>`.

### 2. Plain-English Data Model workspace
- Rename surface copy: business concepts / relationship graph / validate data model — never lead with Fuseki/OWL.
- **Primary pane**: `OwlGraphViewer` + concept list (`OwlClassTree`) + selected concept editor (`OwlClassPanel`).
- **3-tab inspector** (`Details` | `AI suggestions` | `Links`):
  - Details: selected concept label/owner function (enterpriseFunctions) + thesaurus map/promote.
  - AI suggestions: `AiLinkSuggestionsPanel`.
  - Links: BPMN step links + goal links (`BpmnLinkPanel`, `GoalLinkPanel`).
- Remove header `"Continue to teleology"` (WizardFooter → Target State).
- Remove `ObjectivesContextPanel` from Step 3.
- **`Technical details` disclosure** (collapsed by default): knowledge-graph service status (plain `"Data service online/unavailable"`), graph URI, selected concept OWL URI, raw SHACL focus/path when validating.
- `StatusBanner` for all status/success/warning/error; CSS tokens only (zero hardcoded hues).
- `notifyWizardProgressChanged` after successful mutations.
- Custom origin: empty-graph empty state — `"Custom process — add business concepts here"`; no forced baseline load.

### 3. Component hygiene
- `OwlClassPanel`: client label first; URI only inside Technical details (or panel-level disclosure); `enterpriseFunctions` for owner picker; plain `"Select a business concept…"`.
- `ShaclViolationsPanel`: severity via `--status-warning-*`; message first; Focus/Path inside nested Technical details.
- Remaining ontology components: replace amber/emerald/violet literals with semantic tokens.

### 4. Backend (`ontology_router`, `fuseki_client`, `agents_router`)
- Replace `_validate_stream` → `validate_stream_or_custom`.
- `initialize` / graph load: resolve `sourceIndustry` for `origin=copied`; for `origin=custom` / `is_custom_stream_type`, seed blank ontology graph (minimal TTL or empty graph) — never call baseline TTL for custom.
- `_load_ontology_payload`: skip auto-baseline for custom empty graphs.
- `draft_ontology_links`: `validate_stream_or_custom`.
- Pure + integration tests in `test_step3_data_model.py`; keep `test_ontology_shacl.py` green.

### 5. Blueprint
1. Backend custom/copied ontology + tests.
2. Frontend page + workspace refactor + Technical details + 3-tab + StatusBanner + CSS tokens.
3. Update `shell-type.test.ts` Step 3 coverage; run gates.

## Pillars

- P1 applies — This design covers Step 3 before source edits.
- P2 applies — Reuses StreamTabs, StatusBanner, OwlGraphViewer, ontologyService, fuseki_client; 0 new packages. Minimal blank-graph seed for custom only.
- P3 gap — PB-103.
- P4 applies — Unit/integration tests for custom blank graph, copied sourceIndustry, validate_stream_or_custom; web tests for plain-English chrome + CSS tokens.
- P7 applies — Strict TS; Pydantic V2; async FastAPI where touched.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 n/a — Existing LLM draft-links path unchanged beyond stream validation.
- P11 applies — URIs/labels treated as data; React-escaped; SPARQL via existing fuseki helpers.
- P12 applies — No secrets.
- P13 applies — No weakened gates; custom baseline absence fails closed into blank graph, not fake baseline.
- P14 applies — Extend shell-type / nested honesty pins in same diff.
- P15 applies — Empty custom graph ≠ load failure ≠ Fuseki down (three distinct states).
- P16 applies — Failed save/validate/link keep prior graph selection; StatusBanner error + Retry on load.

## Deviations

none

## Dependencies

none

## Levers

- `intuitive-journey` — Plain-English Data Model; Technical details collapsed; WizardFooter only for Continue.
- `failure-is-not-a-result` — Empty custom graph, Fuseki unavailable, auth required distinct.
- `matches-the-existing-component-language` — StatusBanner + CSS tokens; zero raw hues.
- `single-source-of-truth` — enterpriseFunctions for concept owner; stream displays from current-flow-model.
- `validate-on-the-receiving-side` — validate_stream_or_custom on ontology routes.
- `no-redundant-artifacts` — Drop Continue-to-teleology + ObjectivesContextPanel from Step 3.
- `ambiguous-signals` — Technical details never implied as required for workshop progress.
- `test-the-contract` — Assert blank custom graph, copied industry resolution, CSS purity.

## Sign-off

- Reviewer: builder self-check (Step 3 slice)
- Date: 2026-11-22
- Gates: `npm test` (110 pass); `pytest services/api/tests/test_step3_data_model.py` + `test_ontology_shacl.py` (8 pass); ruff Step3 files clean; eslint ontology Step3 files clean
- Levers pass count at sign-off: 0 open findings
- Status: ready for owner review before Step 4
