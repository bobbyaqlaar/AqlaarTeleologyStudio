# Critical Review Report — OTS Code & Documentation

**Date:** 2026-08-14  
**Scope:** Repository-wide (API, web, ingest surface, docs)  
**Method:** Four iterative review passes; each pass adds or confirms findings.  
**Status:** Report complete — actions listed in §6.

---

## Pass 1 — Broad discovery (explore)

### Implementation gaps (auth / co-edit)

| ID | Finding | Evidence |
|----|---------|----------|
| G1 | Teleology `set_status` has **no** `require_edit_unit` while `update_row` does | `teleology_router.py` `set_status` vs `update_row` |
| G2 | `process_model_router` has **zero** `ActorDep` / scope — all CRUD unguarded | No matches for ActorDep/require_ |
| G3 | Comments `create` spoofs actor from payload; no scope on `function_unit` | `comments_router.py` |
| G4 | Comment `resolve` has ActorDep but no unit scope | same |
| G5 | Accepting solution option can mutate teleology ambitions without unit check | `solutions_router.set_option_status` |
| G6 | Stream approval + engagement delete: actor logged, no consultant/scope gate | `engagements_router` |
| G7 | Connector `update_mapping` has no ActorDep / audit | `connectors_router` |
| G8 | Ontology BPMN link scopes OWL class only, not target step’s function unit | `create_link` / `_require_class_scope` |
| G9 | Reality calls full `build_alignment_report` then slices one stream — double Fuseki/Postgres join | `reality_router` → `alignment_router` |

### Redundant code

| ID | Finding | Locations |
|----|---------|-----------|
| R1 | `VALID_STREAMS` / stream id list copied ≥6× (API) + 4× `STREAM_IDS` (web pages) + ingest `ALL_STREAMS` / `STREAM_ORDER` | `fuseki_client`, `process_router`, `reality_router`, `gaps_router`, `agents_router`, `db.STREAM_TYPES`; 4 stream pages; ingest |
| R2 | `_extract_tasks` defined private in `gaps_router`, imported by 5 other routers | alignment, reality, agents, connectors, export |
| R3 | Same BPMN regex parser on web: `extractTasksFromXml` in `process-store.ts` | Parallel to Python `_extract_tasks` |
| R4 | `EMPTY_ORG` triplicated | teleology_router, agents_router, alignment_router |
| R5 | Fuseki `fetch_graph` + bare `except → []` repeated | alignment, reality, agents, gaps, engagements progress |
| R6 | Ontology `request` / `OntologyApiError` clones `apiFetch` / `BackendApiError` | `ontology-service.ts` vs `backend.ts` |
| R7 | Stream chip switcher reimplemented vs `StreamTabs` | teleology-workspace, alignment-workspace |
| R8 | Accept/Dismiss card chrome duplicated | `initiative-card`, `solution-option-card` |
| R9 | ObjectivesContextPanel + GoalLinkPanel both on ontology (overlap) | ontology-workspace |
| R10 | Org theme labels local copies; `ORG_THEME_MAP` unused | initiative-card, alignment-heatmap |

### Docs / product debt

| ID | Finding |
|----|---------|
| D1 | Root README roles still “stakeholder comment/approve only” — contradicts UserManual / SPECS §6.2 / 2026-07-18 design |
| D2 | Phase-1 design (2026-06-11) still primary README link; omits Reality + co-edit |
| D3 | DemoScript Scene 10 “don’t edit maps” vs Scene 6b “co-edit”; demo E2E skips Reality |
| D4 | `TODO-implementation-plan.md` (~293 lines) conflicts with ARCHIVE (connectors done, OpenRouter primary) — PB-035 still open |

### Dead / unused

| ID | Finding |
|----|---------|
| U1 | Dead exports: `getProcessState`, `resetEngagementStore`, `resetTeleologyStore`, `ORG_THEME_MAP` |
| U2 | Unused UI primitives: `sheet.tsx`, `separator.tsx` (no importers) |
| U3 | Legacy flat `data/baselines/*.ttl` (5 files) — PB-031 still open |

---

## Pass 2 — Verification & depth

**Confirmed:** G1–G9, R1–R10, D1–D4, U1–U3 via grep/read.

**New / refined:**

| ID | Finding |
|----|---------|
| G10 | `canEdit` aliased to `canEditAll` in role-context — stakeholders always `canEdit === false`; easy to miss scoped editors if callers use wrong flag |
| R11 | Timestamp formatting ad hoc (`formatTimestamp` in connector-card vs `toLocaleString` in audit/comments) — extract `formatDateTime` |
| R12 | `_now()` in teleology_router duplicates `db.now_iso` |
| R13 | Lazy `from scope import require_consultant` only in `load_baseline` — inconsistent with top-level imports elsewhere |
| O1 | Ontology class mutations: `_require_class_scope` fetch + mutate + refetch (+ sometimes `_class_or_404`) = 2–3 full graph loads per edit |
| O2 | Two BPMN parsers with different semantics: regex id/name vs ElementTree+lanes in `process_model_router._parse_baseline_tasks` — unify with optional `include_lanes` param |

---

## Pass 3 — Cross-layer DRY & service architecture

| ID | Finding |
|----|---------|
| R14 | Silent `catch { mock }` across engagement/process/teleology/stream/review services — masks 403/401 as “offline”; need shared `withApiFallback(fn, { onlyNetwork?: true })` |
| R15 | Hybrid services live under `lib/mock/services/` — naming lies; new code goes to wrong folder |
| R16 | Stream id constant exists in **three packages** (web TS, API Python, ingest Python) with no single source of truth — generate from one JSON/YAML or document “API fuseki_client is canonical, web mirrors” |
| R17 | Unsafe `as ValueStreamType` / `as FunctionalUnit` on Selects instead of parse helpers with parameters |
| G11 | Gaps `analyze` ungated (any caller can burn LLM); agents drafting is consultant-only — inconsistent |
| D5 | `SPECS.md` §1 “In scope” bullets omit Reality/co-edit while §3/§6 include them — internal inconsistency |
| D6 | Manual test script “OpenRouter fallback” wording vs OpenRouter-primary everywhere else |

**Pass 3 note:** Highest-ROI shared libs crystallize as:

1. **API:** `stream_ids.py` / `bpmn_utils.py` / `fuseki_safe.py` / extend `scope.py` with FastAPI deps  
2. **Web:** `parseValueStreamId`, unify `apiFetch`, `withApiFallback`, `formatDateTime`, shared `StreamChipBar`, `DraftActionCard`

---

## Pass 4 — Stabilization (no major new themes)

Re-scan for additional clusters:

- No further distinct duplication families beyond Pass 1–3.
- Confirmed process-model remains fully open (G2).
- Confirmed README role table still stale (D1).
- Flat baselines still present (U3).
- E2E suite (5 tests) and Reality route are real; demo flow still skips Reality (D3).

**Pass 4 conclusion:** Finding set is stable. Further review would be nit-picking unless refactor lands and re-audit is scheduled.

---

## Summary matrix (severity)

| Severity | IDs | Theme |
|----------|-----|--------|
| **Critical (security/correctness)** | G1–G7, G2 especially | Scoped-coedit holes; process-model unauthenticated |
| **High (perf / architecture)** | G9, O1, R2, R5, R14 | Double joins; silent mock fallback; private cross-imports |
| **Medium (DRY / maintainability)** | R1, R3–R4, R6–R13, R15–R17, G10 | Shared libs + naming |
| **Low (docs / cleanup)** | D1–D6, U1–U3 | Stale docs, dead files |

---

## §6 — Action list (architect / designer)

Ordered for risk → leverage → polish. Prefer **parameterized shared helpers** over new near-copies.

### P0 — Close security / co-edit holes (1–2 days) — **DONE 2026-08-14**

1. ~~**Gate teleology status**~~ — `require_edit_unit` on `set_status`
2. ~~**process_model_router mutations**~~ — `ActorDep` + `require_consultant` on all writes
3. ~~**Comments**~~ — identity from `ActorDep`; `require_consultant` on resolve
4. ~~**Solutions accept**~~ — consultant-only status; `require_edit_unit` before teleology materialize
5. ~~**Engagements**~~ — `require_consultant` on delete; `require_reviewer` on stream approval
6. ~~**Connectors `update_mapping`**~~ — consultant + audit
7. ~~**Tests**~~ — `apps/web/e2e/p0-scope-gates.spec.ts` + manual API script (all 403/identity checks pass)

### P0 leftovers (optional follow-ups)

- Ontology `create_link` still scopes OWL class only (G8 — was High, not P0 list)
- Gaps `analyze` still ungated (G11)

### P1 — Shared API library (1–2 days) — **DONE 2026-08-14**

8. ~~`stream_ids.py`~~ — `VALID_STREAMS`, `STREAM_TYPES`, `validate_stream`
9. ~~`bpmn_utils.py`~~ — `extract_tasks` / `extract_baseline_task_units`
10. ~~`fuseki_safe.py`~~ — `fetch_graph_or_empty`
11. ~~`org_themes.py`~~ — `EMPTY_ORG` / `ORG_THEMES`
12. ~~`ConsultantDep`~~ in `scope.py`; wired on agents, `save_xml`, `load_baseline`, delete
13. ~~Reality~~ uses `build_alignment_stream_slice` (one stream, not full report)

### P2 — Shared web library + Hybrid Ask — **DONE 2026-08-14**

14–19, 21–22 landed. Item 20 deferred (GoalLink stays separate).  
Hybrid Ask (rail/focus/discuss) on Workshop + Reality. Spec: `2026-08-14-hybrid-ask-p2-design.md`.

### P3 — Docs truth (half day) — **DONE 2026-08-14**

23–26: README roles/co-edit + design links; SPECS §1 Reality/Ask; DemoScript Scene 10; demo flow Scene 6b; TODO plan frozen (PB-035); manual test OpenRouter primary.

### P4 — Cleanup (opportunistic) — **DONE 2026-08-16**

27–29: Dead exports + unused `sheet`/`separator` removed; `ORG_THEME_MAP` wired; flat baselines deleted (PB-031); `fetch_class` avoids full-graph re-fetch on ontology mutations.

### Out of scope for this cleanup wave

- PB-022 Actor–Method as default UX (product choice).  
- Live connector credentials / multi-tenant hardening.  
- Unifying web+Python BPMN parsers into one binary (keep mirrored algorithms + shared test fixtures instead).

---

## Suggested execution sequence

```
Week 1: P0 (security) → P1 stream/bpmn/scope deps
Week 2: P2 web DRY + P3 docs
Ongoing: P4 cleanup with each PR touching those files
```

**Definition of done for shared-lib wave:** no local `VALID_STREAMS` / `STREAM_IDS` copies; no `from gaps_router import _extract_tasks`; ontology uses `apiFetch`; teleology status + process-model + comments scoped; README/SPECS/DemoScript agree on co-edit + Reality.
