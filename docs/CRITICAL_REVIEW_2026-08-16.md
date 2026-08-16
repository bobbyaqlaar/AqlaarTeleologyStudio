# Critical Review Report — OTS Code Duplication, Gaps & Redundancy

**Date:** 2026-08-16  
**Scope:** Repository-wide (API, web, ingest, industry agent, docs)  
**Method:** Parallel explore (Python / web / docs) + spot verification  
**Predecessor:** [CRITICAL_REVIEW_2026-08-14.md](./CRITICAL_REVIEW_2026-08-14.md) (P0–P4 waves largely done)  
**Status:** Report complete — recommended actions in §5.

---

## Executive summary

Aug 14 cleanup landed shared `stream_ids.py`, `bpmn_utils.extract_tasks`, scope gates, flat-baseline delete. **New debt is mostly cross-layer constants still triplicated, twin BPMN emitters, dual web API folders, and docs that still say “draft mappings / shallow generic / eTOM deferred” after PB-011–013.** Security leftovers G8/G11 remain.

| Band | Count |
|------|-------|
| High | 12 |
| Med | 14 |
| Low | 8 |

---

## §1 — Duplicated / near-duplicated code

### High

| ID | Finding | Evidence | Action |
|----|---------|----------|--------|
| R1 | Stream ids/labels still multi-homed after `stream_ids.py` | `stream_ids.py`; ingest `ALL_STREAMS` / `STREAM_ORDER` / `STREAM_LABELS`; `export_router.STREAM_LABELS`; `discovery._STANDARD_STREAMS`; `ttl.STREAM_ROOTS` (label casing drift); web `VALUE_STREAM_*` | Single registry (extend `stream_ids` or `services/shared/streams.py`); web consume API/profile or codegen |
| R2 | Twin linear BPMN generators | `ingest/emitters/bpmn.py` ↔ `api/process_model_bpmn.py` (same NS + geometry constants) | Shared `render_linear_bpmn(tasks)` |
| R3 | Function-unit catalog ×4+ | `profiles.FUNCTION_UNIT_LIBRARY`; `ingest/validate.FUNCTION_UNITS`; `discovery._BASE_UNITS` (subset); `refine.VALID_FUNCTION_UNITS`; web `FUNCTION_UNITS`; `agents_router.FUNCTION_UNIT_IDS` | One frozenset / catalog file |
| R4 | Dual web service layers | `apps/web/lib/api/*` vs `lib/services/*` both on `apiFetch`; inconsistent `withApiFallback` | One folder; use or delete fallback helper |
| R5 | Stream switcher UI ×2 | `StreamChipBar` (state) vs `StreamTabs` (route) | One `StreamSwitcher` with mode |
| R6 | Empty-baseline gate ×4 | Reality / Teleology / Alignment / Workshop copy-paste | Shared `NoBaselinesEmptyState` |
| R7 | Ask→process mutation handlers ×2 | `reality-workspace` + `workshop-workspace` `handleAskAnswer` | Hook `useAskProcessMutations` |
| R8 | TS↔Python DTO + constant mirrors | `lib/types` ↔ Pydantic; `SYSTEM_CATALOG` ↔ `SYSTEM_IDS`; `ORG_THEMES` | OpenAPI codegen or shared JSON catalogs |

### Med

| ID | Finding | Evidence | Action |
|----|---------|----------|--------|
| R9 | Identical APQC `_parent_id` / `_level` | `parsers/apqc_xlsx.py` ↔ `apqc_pdf.py` | `parsers/hierarchy.py` |
| R10 | `_concept_uri` duplicated | `align.py` ↔ `emitters/skos.py` | One helper |
| R11 | Manifest load/save cloned | `industry_agent/agent.py` ↔ `seeds.py` | Shared `io_manifest.py` |
| R12 | Emit orchestration loop cloned | CLI `emit` ↔ agent `_emit_and_validate` | `emit_industry_baselines(...)` |
| R13 | `DEFAULT_INDUSTRY` twice | `fuseki_client` + `profiles` | One constant |
| R14 | Module-level `FusekiClient()` ×9 | routers each construct | Lifespan singleton / Depends |
| R15 | Thin `_validate_stream` wrappers | ontology + process routers | Call `validate_stream` directly |
| R16 | Thesaurus search UI overlap | `ThesaurusPanel` ↔ `ConceptPicker` | Shared `useThesaurusSearch` |
| R17 | Goal-link chrome overlap | `GoalLinkPanel` ↔ `ObjectivesContextPanel` | Shared primitive + density variants |
| R18 | `InitiativeCard` bypasses `DraftActionCard` | solutions use shared card; initiatives reimplement | Route through `DraftActionCard` |
| R19 | Dead service methods / imports | `streamService.listBaselines/getBaseline/getEngagementStreams`; `processService.saveMeta`; unused `withApiFallback` imports | Delete |
| R20 | Industry label map vs disk discovery | `industries.ts` static subset vs `listBaselines()` | Prefer API; keep `industryLabel` fallback only |

### Low

| ID | Finding | Action |
|----|---------|--------|
| R21 | Stub `main.py` (“Hello from ots!”) | Delete or real entry |
| R22 | `profiles.stream_types_for` unused | Use or delete |
| R23 | `pyshacl` in pyproject, unused (PB-030) | Wire or drop |
| R24 | Obsolete `ReferenceDocs/moda_spider.py` | Archive/delete; docs → `crawl_moda.py` |
| R25 | Ad hoc timestamps vs `formatDateTime` | Standardize |
| R26 | `OntologyApiError` alias | Collapse to `BackendApiError` |
| R27 | `processModelService.fetchGeneratedBpmn` raw fetch | Use shared text helper |
| R28 | Private `_to_model` / `_or_404` name clones | Ignore unless building CRUD kit |

**Already DRY (do not “fix”):** industry agent reuses ingest emitters + `llm.generate_json`; `bpmn_utils.extract_tasks` shared on API read path.

---

## §2 — Gaps (security / product / backlog)

### Security leftovers (from Aug 14, still open)

| ID | Finding | Evidence |
|----|---------|----------|
| G8 | Ontology BPMN link scopes OWL class only, not target step unit | `ontology_router.create_link` → `_require_class_scope` only |
| G11 | `gaps/analyze` ungated — burns LLM | `gaps_router.analyze` — no `ActorDep` / consultant |
| G3r | Comment `function_unit` still from payload | `comments_router` — identity fixed; unit not `require_edit_unit` |
| G10 | `canEdit === canEditAll` | Stakeholders always `canEdit: false`; must use `canEditUnit` |

### Product / backlog gaps

| ID | Finding | Notes |
|----|---------|-------|
| P-AM | Actor–Method UX not default / thin UserManual | PB-022 / PB-033 |
| P-SHACL | `shapes.ttl` never written | PB-030; `pyshacl` unused |
| P-001 | Live SF/Jira creds | Operator; 503 until set |
| P-010 | Backlog still Open | **YAML all `approved` (34)** — close or re-scope |

### Dual process tracks

Classic BPMN workspace + Actor–Method process-model remain parallel (PB-022). Not accidental duplication until product picks a default.

---

## §3 — Docs drift & redundancy

| ID | Finding | Severity |
|----|---------|----------|
| D1 | README ~L80: eTOM/SID + standards agent “deferred post-v1” — **false** (telecom + industry agent shipped) | High |
| D2 | SPECS/UserManual/README still narrate **draft** mappings as current; PB-012 removed all `AGENT-GENERATED DRAFT` | High |
| D3 | TODO plan still says generic “shallow / P2P 11 classes” — false after PB-013 (~115 classes, max_level 4) | Med |
| D4 | PB-010 Open vs all-approved YAML | Med |
| D5 | Actor–Method + seed promote under-documented in UserManual/README | Med |
| D6 | Bootstrap duplicated UserManual ↔ OPERATIONS | Low |
| D7 | TODO + CRITICAL_REVIEW linked as peers of SPECS without “historical” banner | Low |

**Verified fixed since last review:** education c2m/t2r filled; draft markers gone; flat baselines deleted; sheet/separator removed; Hybrid Ask in DemoScript.

---

## §4 — What improved since 2026-08-14

- Shared `services/api/stream_ids.py` + many routers import it (ingest/web still lag).
- Shared `bpmn_utils.extract_tasks` (read path).
- P0 scope gates + e2e; PB-031 flat baselines gone; unused sheet/separator deleted.
- PB-011–013: curated industry YAML; deepened generic baselines.
- Industry agent LLM refine + seed sync (PB-014) reuses `llm.py`.

---

## §5 — Recommended next slices (priority)

**Status 2026-08-16 (this wave):** items 1–6 largely done in code (docs truth, G11/G8/G3r, dead web cleanup, stream/function-unit catalogs, `linear_bpmn.py`, NoBaselinesEmptyState + Ask process mutations hook). Remaining: systems/OpenAPI codegen, fuller StreamSwitcher merge, workshop Ask DRY, PB-022/033, PB-030.

1. ~~**Docs truth pass**~~ — done (README, SPECS, UserManual; PB-010 archived).
2. ~~**Security leftovers**~~ — done (G11 consultant gate; G8 step-unit on link/unlink; G3r `require_edit_unit` on comments).
3. ~~**Dead web cleanup**~~ — done.
4. ~~**Shared catalogs**~~ — streams + function units shared; systems/OpenAPI still open.
5. ~~**Shared BPMN renderer**~~ — `services/api/linear_bpmn.py`.
6. **UI DRY** — NoBaselinesEmptyState + `useAskProcessMutations` shipped; StreamTabs/ChipBar still dual entrypoints.
7. **Product path:** PB-022/033 Actor–Method default + E2E, or PB-030 SHACL.

---

## §6 — Out of scope / false positives

- Separate HTTP clients (Fuseki, Jira/SF, OpenRouter, MODA) — different concerns.
- Industry PCF caches / baselines — data, not code clones.
- Presenter Workshop vs AppShell Reality — structural difference; only mutation/Ask patterns overlap.
