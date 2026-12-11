# Ontology-Teleology Studio — Product Archive

**Purpose:** Completed product-backlog items (historical record).  
**Open work lives in:** [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md)

**Governance:** When a backlog item is completed, **move it from PRODUCT_BACKLOG.md into this file** (with completion date and short evidence note). Do not keep done items in the open backlog.

---

## How to read this archive

Each entry: **ID · Title · Completed · Evidence / notes**.

Detailed session notes remain in [TODO-implementation-plan.md](./TODO-implementation-plan.md) (legacy tracker).

---

## Phase 0 — Repo hygiene

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| P0.1 | Extended `.gitignore`, branch `main`, initial commit | 2026-07-08 | `bc74a87` |

---

## Phase 1 — Ingestion & semantic baselines

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| P1.1 | Ingest scaffold (`services/ingest/`) | 2026-07-08 | parsers, emitters, CLI |
| P1.2 | APQC xlsx + PDF parsers; MODA crawl/parser | 2026-07-08 | eTOM 3198 / SID 5124 |
| P1.3 | Stream mapping YAML; TTL / SKOS / BPMN emitters | 2026-07-08 | generic + telecom |
| P1.4 | Basic validate (labels, functionUnit, precedes) | 2026-07-08 | SHACL shapes still open → backlog |
| PB-030 | SHACL shapes + `ots-ingest validate` + runtime class-field gate | 2026-08-17 | shapes.ttl; services/ingest/shacl_validate.py; ingest validate; class PATCH gate; Validate stream UI |
| P1.5 | Telecom baselines from eTOM; APQC↔eTOM alignment emit | 2026-07-08 | 13 candidates still need human review → backlog |
| P1.6 | `hr` function unit across web/ingest | 2026-07-08 | Bobby-approved |

---

## Phase 2 — API semantic layer & workshop UI

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| P2.1 | Baselines by industry; thesaurus search; concept mapping | 2026-07-08 | Fuseki graphs |
| P2.2 | Industry picker, system mapping, thesaurus panel, API BPMN | 2026-07-08 | Phase 3 workshop features in plan naming |
| P2.3 | Systems coverage matrix | 2026-07-09 | `5416eef` |

---

## Phase 4 — Persistence, LLM, governance

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| P4.1 | Postgres core (engagements, streams, process) | 2026-07-09 | host :5434 |
| P4.2 | Comments + teleology in Postgres; live review queue | 2026-07-09 | `3d60321` |
| P4.3 | Alembic migrations | 2026-07-10 | stamp + upgrade |
| P4.4 | Live LLM gap analysis + OpenRouter path | 2026-07-09/10 | later: OpenRouter **primary** |
| P4.5 | Audit trail + CSV | 2026-07-10 | |
| P4.6 | Watermarked PDF export (API) | 2026-07-10 | |
| P4.7 | Playwright consultant-flow E2E | 2026-07-10 | extended 2026-07-12 |
| P4.8 | API OIDC + Keycloak realm | 2026-07-10 | |
| P4.9 | Web SSO PKCE + token proxy | 2026-07-11/12 | `/api/auth/token` |
| P4.10 | Engagement delete + E2E teardown | 2026-07-12 | |
| P4.11 | PDF + audit UI | 2026-07-12 | `41d05a7` |
| P4.12 | Real Salesforce/Jira connectors (API + Postgres) | 2026-07-11 | `fd6f425` |
| P4.13 | Connectors web API-only (remove mock store) | 2026-07-12 | |

---

## Phase 2 (product) — Alignment, agents, workshop

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| A.1 | Shared `llm.py`; gaps_router refactor | 2026-07-11 | |
| A.2 | Alignment API + heatmap UI | 2026-07-11 | |
| A.3 | Goal links (`ots:supportsGoal`) | 2026-07-11 | |
| A.4 | Gap-bridge agent + solution options | 2026-07-11 | |
| A.5 | Draft initiatives (≥2 streams) | 2026-07-11 | |
| A.6 | Workshop mode presenter | 2026-07-11 | |
| A.7 | Draft teleology / process tags / ontology links | 2026-07-11/12 | draft-then-verify |
| A.8 | Agent event triggers (baseline + ontology ready) | 2026-07-12 | 60s debounce + banners |
| A.9 | OpenRouter as primary LLM route | 2026-07-12 | Claude fallback |
| A.10 | E2E: alignment → bridge → initiatives → workshop + SSO | 2026-07-12 | `demo-script.spec.ts` |
| A.11 | Guided journey / progress stepper fix | 2026-07-11 | `98dc3f8` |
| PB-020 | Agent scheduling (external cron + per-engagement prefs) | 2026-08-17 | Spec: `docs/superpowers/specs/2026-08-17-agent-scheduling-design.md`; docs updated `.env.example`, `OPERATIONS.md`, `SPECS.md`, `UserManual.md`; commit `docs: archive PB-020 agent scheduling` |
| PB-023 | Engagement-level edit UI for functionUnits / valueStreams config | 2026-08-17 | Spec: `docs/superpowers/specs/2026-08-17-engagement-config-edit-design.md`; docs updated: `UserManual.md`, `SPECS.md`, `PRODUCT_BACKLOG.md`; commit `docs: archive PB-023 engagement config edit` |
| PB-021 | Optional BPMN customization drafting agent | 2026-08-18 | Spec: `docs/superpowers/specs/2026-08-18-bpmn-structure-draft-design.md`; docs updated: `SPECS.md`, `UserManual.md`, `PRODUCT_BACKLOG.md`; commit `docs: archive PB-021 BPMN structure drafting agent` |
| PB-032 | Dedup minor eTOM/SID thesaurus duplicate concepts | 2026-08-19 | Spec: `docs/superpowers/specs/2026-08-19-thesaurus-dedup-design.md`; CLI `ots-ingest thesaurus-dedup`; report `services/ingest/mapping/thesaurus-dedup-report.md`; `skos.emit` skips duplicate `(name, parent_id)` for etom/sid; docs updated: `OPERATIONS.md`, `SPECS.md`, `UserManual.md` |
| PB-002 | Document ops runbook for shared Postgres with other local apps | 2026-08-20 | Spec: `docs/superpowers/specs/2026-08-20-postgres-shared-host-runbook-design.md`; OPERATIONS §2.4 (port diagnose/remap, per-project volumes, teardown); SPECS + UserManual pointers |
| PB-034 | SSO-required mode E2E (`OTS_AUTH_MODE=required`) | 2026-08-24 | Spec: `docs/superpowers/specs/2026-08-23-sso-required-e2e-design.md`; `apps/web/e2e/sso-required.spec.ts`; `apps/web/e2e/lib/keycloak.ts`; Playwright project `sso-required` |
| PB-036 | Unify remaining `services.api.*` imports to bare `db_models` / `agent_schedule` | 2026-08-25 | `agents_router.py` + `engagements_router.py` use bare `agent_schedule`; bpmn endpoint tests import bare modules so `pytest services/api/tests` is 33 passed |
| PB-037 | Required-mode UI reads fail auth cleanly with no mock fallback on 401 | 2026-08-25 | Spec: `docs/superpowers/specs/2026-08-25-required-mode-ui-auth-reads-design.md`; cookie `ots_access_token` via `ACCESS_TOKEN_COOKIE`; logout fetch uses `keepalive: true`; centered `engagement-list.tsx` empty state “Sign in to see engagements” + Sign in with SSO; `e2e/sso-required.spec.ts` unauth list is not mock Acme; required-mode GET list + GET by id use `ActorDep` (keep get auth) |
| PB-038 | SSO access-token refresh for Keycloak session lifetime | 2026-08-25 | Spec: `docs/superpowers/specs/2026-08-25-sso-token-refresh-design.md`; cookies `ots_access_token` via `ACCESS_TOKEN_COOKIE` + `ots_refresh_token` via `REFRESH_TOKEN_COOKIE`; `POST /api/auth/refresh`; middleware idle RSC Bearer; `e2e/sso-required.spec.ts` after SSO refresh 200 |
| PB-044 | ActorDep on GET handlers that write tenant rows | 2026-08-25 | Plan: `docs/superpowers/plans/2026-08-25-actordep-get-write.md`; `ActorDep` on teleology GET, process GET, connector list+mappings GET; `test_get_write_auth.py` required-mode 401 and no row commit; `with-api-fallback.test.ts`; required list/get-by-id 401 |
| PB-045 | ActorDep on remaining tenant GETs + 401 siblings | 2026-08-25 | Plan: `docs/superpowers/plans/2026-08-25-tenant-get-actordep.md`; comments/alignment/reality/solutions/process-model/audit/ontology graph; connector preview/apply rethrow 401; `fetchGeneratedBpmn` via `apiDownload` |
| PB-046 | SSO fail-closed + empty vs error vs sign-in | 2026-08-25 | Rubric over PB-038 skip/Acme/keep-on-fail; `sso-required` throws if Keycloak down; failed refresh clears cookies; list/workspace `auth`/`error`/`empty`/`ready` via `runWorkspaceLoad` |

---

## Multi-industry genericity (P1 objective)

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| MI.1 | Emit from industry PDF caches; retail/utilities baselines | 2026-07-13 | fixed `apqc.ttl` eTOM pollution |
| MI.2 | Industry-standards agent (`ots-industry-agent`) | 2026-07-13 | 13 industries; manifest drift check |
| MI.3 | Catalog-driven web industry list | 2026-07-13 | `listBaselines()` |
| MI.4 | Per-engagement config from industry profiles | 2026-07-13 | Alembic `c4e7a1b9d2f0` |
| MI.5 | Dev server default port 3001 | 2026-07-14 | avoid AgenticFramework :3000 |

---

## Actor–Method process model

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| AM.1 | Design spec approved | 2026-07-13 | `2026-07-13-actor-method-process-model-design.md` |
| AM.2 | Phase 1 backend (tables, validate, BPMN gen) | 2026-07-13 | Alembic `d5f8b2a1c3e4` |
| AM.3 | Phase 2 seed-from-baseline | 2026-07-13 | |
| AM.4 | Phase 3 workshop UI + severity + apply-fix + input bind | 2026-07-13–15 | process-model workspace |

---

## Reality ↔ Objectives + scoped co-edit

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| RO.1 | Scoped co-edit (`canEditUnit` / API `scope.py`) | 2026-07-18 | Stakeholder function-unit mutations |
| RO.2 | Reality API + three-pane workspace | 2026-07-18 | `/reality`, `reality_router` |
| RO.3 | Workshop teleology chips + baseline-diff + inline scoped edit | 2026-07-18 | |
| RO.4 | Objectives context panels on Process/Ontology | 2026-07-18 | |
| RO.5 | Spec + UserManual interview path + Playwright | 2026-07-18 | `reality-scoped-edit.spec.ts` |

---

## Documentation (prior pack)

| ID | Item | Completed | Notes |
|----|------|-----------|-------|
| D.1 | Specs / user manual / DemoScript (initial) | 2026-07-12 | superseded by formal set 2026-07-18 |
| D.2 | Docs refresh for 13 industries + agents | 2026-07-15 | |

---

## Explicitly closed / superseded

| Former backlog note | Resolution |
|---------------------|------------|
| “Connectors state mock-only” | Superseded — API Postgres connectors + web API-only |
| “Anthropic credits required for LLM” | Superseded — OpenRouter primary |
| “Agent triggers button-only” | Superseded — event triggers shipped (scheduling still open → backlog) |
| PB-031 · Delete legacy flat `data/baselines/*.ttl` | 2026-08-16 — removed; `baseline_path` industry-only |
| PB-035 · Reconcile `TODO-implementation-plan.md` | 2026-08-14 — file frozen; backlog + archive are the queue |
| PB-014 · LLM refine + seed vocab refresh on industry agent | 2026-08-16 — `--llm-refine`, `sync-seeds` / `check-seeds`; `refine.py` + `seeds.py` |
| PB-011 · Curate Education c2m / t2r stream subtrees | 2026-08-16 — filled from Education PCF; baselines re-emitted |
| PB-012 · Review all AGENT-GENERATED DRAFT stream mappings | 2026-08-16 — all industry `streams_*.yaml` curated (retail-quality); draft markers removed |
| PB-013 · Deepen generic APQC baselines via `streams.yaml` | 2026-08-16 — more L2 prefixes + max_level 4; re-emitted generic TTL/BPMN |
| PB-010 · Human review of APQC↔eTOM alignment candidates | 2026-08-16 — all 34 rows `status: approved` in `apqc-etom.yaml` |
| PB-101 · Security harness placeholders | 2026-11-23 — local `process-gate security check` passes. SEC-RISK-001, SEC-AGENCY-001, and SEC-MOD-001 pass. SEC-BUDGET-001 and SEC-SELF-001 are not_applicable (`runtime/` is gone); that is not a measured pass. SEC-EVAL-001 stays a declared gap |
| PB-070 · False deploy, auth off outside dev, and `/health` | 2026-11-25 — unwired deploy and auth `off` outside a named dev profile: `17de4a9`. `/health` is HTTP 503 when Postgres is `down` or `not_measured`, and HTTP 200 `ok` only when Postgres and Fuseki both passed. Fuseki down with Postgres up is `degraded`, not `ok`. One-tenant runbook: OPERATIONS §2.5. Startup still continues after a logged init failure. That log is not healthy |
| PB-053 · Stepper marked several items current | 2026-11-25 — the sidebar is gone. The stepper sets `aria-current="step"` on one step, the page's `currentStep`. The engagement home shows no stepper. A stream card highlights Scope because `streams` normalizes to that step. Not clicked: ports 3001 and 8000 did not answer |
| PB-071 · Shell stayed stale after a client write | 2026-11-25 — the stepper refetches progress on `ots:wizard-progress-changed`, and Step 1 save emits that event and refreshes the page. A loaded baseline makes `scope` true, which enables the later steps. The header has no stream count, and there is no sidebar link left on `/streams`. Not clicked: ports 3001 and 8000 did not answer |
| PB-072 · AI draft gates the process map and the ontology | 2026-11-25 — `primaryBeforeDraft` returns the process state or the graph before the draft settles. Gap analysis and the link draft then run on that page. A thrown draft is a warning. It does not replace the page with the load error. An ontology draft claim inside 60 seconds does not start a second call, and the stamp is kept in `localStorage` when the browser has it |
| PB-073 · Untouched baseline reported as every step removed | 2026-11-25 — `compare_to_baseline` returns the baseline as the current picture when no process state is stored, with empty added, removed, and changed lists, and `customised` false. Reality says "Not customised". A stored process can still record a removal. The Steps tab for a native or copied stream says the baseline is loaded and the actor-method list has not been seeded |
| PB-074 · Empty alignment scored 10 from missing feedback | 2026-11-25 — Feedback points are 0 when the unit has no comments, and `max(0, 10 - 2 * open)` only after a comment exists. The breakdown says "No feedback filed" for a count of 0. Bridge gaps returns 409 "Add a goal before bridging gaps." when no unit has a goal, and the button is disabled for that fact. Reality says "No teleology yet" when `teleologyRecorded` is false |
| PB-062 · Consultant-accepted AI labelled Approved | 2026-11-25 — Accepted solution options and initiatives enter the review queue as `accepted`. The badge says "Consultant accepted" and the summary counts them apart from Approved. A stakeholder-approved stream or teleology row stays `approved` |
| PB-057 · Fabricated counts and demo connector values | 2026-11-25 — The baseline catalog no longer stores process or class counts from list position. `listTasks` parses the process API's BPMN, and a missing cache entry returns no tasks. The connector instance URL is the stored URL or empty. Preview no longer returns a simulated error |
| PB-055 · Stream enabled and label were stored and ignored | 2026-11-25 — `enabled: false` drops the stream from the first-loaded choice, workshop, review, connectors, and the alignment report. Progress does not treat a disabled stream's tags or teleology as step evidence. The engagement card counts loaded streams over streams in scope. Review titles use the saved label |
| PB-060 · Stepper check from one stream | 2026-11-25 — Current Flow, Data Model, and Target State are complete only when every enabled loaded stream has the evidence. An empty loaded set is not complete. The check is labelled "complete for every loaded stream in scope" |
| PB-075 · Workshop slide per activity | 2026-11-25 — The deck is the session plan. One sub-process, function unit, or changed step does not bring the other steps. An empty plan builds no slides. The agenda count says it is this session |
| PB-085 · No prepare stage | 2026-11-25 — Workshop opens on Prepare the session. Attendees contribute the function units stored on the participant record. Ask prompts and step capture use the same steps as the slides. A stream with no matching step is named and omitted. The plan lasts for the visit |
| PB-051 · Fixture step ids used as the process | 2026-11-25 — A BPMN link to an id outside the stored process, or the baseline file when nothing is stored, is 422. Connector `bpmn_task` defaults are blank. An id that is not in the process is a conflict and is not applied. Nothing written is not a completed import. The local process seed is empty. A fresh comment uses `Task_9_2_1_3`. Existing databases are not rewritten |
| PB-058 · Missing, denied, and failed looked the same | 2026-11-25 — A 404 is not found and links back. A 403 says "You cannot see this". A 401 stays sign-in. Other failures keep retry. A non-participant stays on the membership 404, which is not labelled denied. An unloaded baseline stays on the stream page and says it is not loaded |
| PB-115 · Committed knowledge graph was stale | 2026-12-05 — rebuilt with `agentsmith gate kg build`. The committed graph still mapped the tree as it was before framework 3.0.0 de-vendored them: 679 nodes, of which 44 under `scripts/**` and 41 under `runtime/**`, while `git ls-files scripts/ runtime/` returned 0 for both. The rebuild is 580 nodes, 0 under either path, and it picks up the 23 `services/api/evidence_*` files the evidence-store branch added when it landed earlier the same day. `bash .githooks/process-gate kg check` → ✅ 412 tracked files, 166 guardrails, 101 edges, and a re-run leaves the tree clean (a failing check regenerates the file in place, so a bare diagnostic run used to dirty it). Found by the 2026-12-04 UI review's remediation plan, which minted this id; the row was never open in the backlog because it was fixed in the same sitting. Does not yet unblock CI: the `"Knowledge Graph is current (Pillar 2)"` step lives in `.github/workflows/ci-python-fastapi.yml`, which GitHub still rejects whole because it calls a missing `./.github/workflows/eval-ttft-live.yml` (plan S4) |
| PB-116 · `ruff format --check .` was red in three API files | 2026-12-05 — `ruff format` with the pinned `ruff==0.15.20` on the three files `--check` named on `126db54`: `services/api/alignment_router.py:252` (a six-argument call rejoined), `services/api/engagements_router.py:973` (a list comprehension rejoined) and `services/api/stream_scope.py:19` (a set comprehension split). Formatting only — the `tokenize` streams of all three are **identical** before and after, ignoring NL, INDENT, DEDENT and COMMENT, and the API suite is **401 passed** either way. Repo-wide: `ruff check .` → `All checks passed`, `ruff format --check .` → `163 files already formatted`, exit 0, where the same command named 3 files before. Mutation-checked: re-wrapping the `stream_scope.py` comprehension makes `--check` name that file again and exit 1, so the green reading is not the check having stopped looking. Found while landing plan S5, once S4 (`88868ae`) made `ci-python-fastapi.yml` loadable and it became worth asking what its steps would do; that step had never run on this `main`. Fixed under its own record, `.agent-rfc/designs/pb-116-ruff-format-residue.md`, because all three files are outside the sixteen scope globs of `workshop-journey-remediation.md`. **GitHub has still executed nothing** — this `main` is unpushed |
| PB-117 · Sign-off screen crashed on a custom stream, and blamed the API | 2026-12-05 — two defects. **(a)** `VALUE_STREAM_META` is a Record over the five canonical families and `ValueStream.type` is an open string (`lib/types/index.ts:67`), so a custom stream indexed to `undefined` and `.shortLabel` threw; `/engagements/eng-f27e122e/review` was replaced by the error boundary. Fixed with `streamMetaFor(id)` and `functionUnitMeta(id)` beside their catalogs, used at **all seven** sites `tsc` reports as TS7053 — the boundary is what the checker can prove, **not** the 34 greps this row first claimed: most of those were already guarded by `parseValueStreamId`. `titleFromCustomSlug` moved from `lib/process/current-flow-model.ts` into the constants module rather than being copied. **(b)** `engagementErrorKind` put everything but 404/403/401 into `"failed"`, whose screen says "The API did not return this view", so a TypeError in our own render was reported as a service outage. New kind `"unexpected"` and a frame that says "This screen failed to render — The error is in the app, not the service." 401→auth and 403→denied are unchanged and asserted; a 401 regression I introduced was caught by the existing test and fixed. **Evidence:** `npx tsc --noEmit` 45 → **38**, `grep TS7053` now empty, `ci-baseline.json` lowered in the same commit; `npm test` **179 pass**; API suite **401 passed**. In the browser on `eng-f27e122e`: `/review` renders and the submit row reads **"Submit Claims Intake"** beside the five canonical streams; with the crash re-introduced the boundary shows the new copy, not the API message. **Declared, not fixed:** Next redacts a *server* component's error before the boundary sees it, so a server-side API failure now reads `"unexpected"` — no worse than the previous blanket `"failed"`, and written into the function's doc comment. Record: `.agent-rfc/designs/pb-117-unguarded-stream-lookup.md` |
| PB-064 · Engagement delete left Fuseki graphs behind | 2026-11-25 — delete clears the seeds graph, every stream type the engagement's config and rows name (so a custom stream too), and then whatever the store still holds under `urn:ots:engagement:{id}:`, which catches a graph whose stream row was already gone. The listing interpolates nothing and the prefix match is a pure function, so `eng-1` does not claim `eng-10`'s graphs. A clear that fails is logged and named in an `engagement.graphs_not_cleared` audit event, with `listed` kept separate from `graphs`; the endpoint still answers 204 because the engagement is committed as deleted before Fuseki is touched. Schedule rows are deleted explicitly with the other twelve tables, and the model now declares the cascade its migration declares — `create_all` DDL compiled and checked, no new migration. Not clicked, and no live Fuseki: the graph calls run against a fake |
| PB-084 · Connector writes trusted the browser | 2026-11-25 — apply derives every key and value from the stored mappings and its own sample and recomputes each status, so a posted item is not written; `ApplyRequest` is the stream alone. Reproduced first: a crafted payload wrote `{'injected': 'pwned'}` into `element_meta["Task_1"]["connectorData"]` on `f31e451`. `connect`, `disconnect`, `preview` and `apply` now require consultant, matching the mapping edit; the GETs stay open to a participant; the "Run preview" button is role-gated so no control offers what the API refuses. Salesforce object and field names must be bare identifiers before reaching SOQL; Jira's JQL is a constant and needs none. Accepted: apply calls the system a second time. Left to PB-083 / PB-095 at the time, and both closed there on 2026-12-04: the SOQL is now built only from names schema discovery returned, and apply names a stored snapshot by id, so the second live call and the "value changed since the preview" consequence are gone too. Not clicked: ports 3001 and 8000 did not answer |
| PB-076 · Connectors first visit lost a race to seed its rows | 2026-11-25 — `_ensure_state` seeds once, whoever gets there first. The request that loses rolls back, re-reads, and serves the winner's rows, so the two concurrent GETs no longer turn into "Couldn't load this workspace" with a working reload. An `IntegrityError` with no rows behind it still raises. Six call sites checked: the seed is each one's first statement, so the rollback discards nothing of theirs. Sibling left open and recorded on R-29: `process_router._ensure_state` has the same shape, with no page found that requests one stream twice at once. Not clicked: ports 3001 and 8000 did not answer |
| PB-063 · Workshop keys taken from the focused control | 2026-11-25 — `workshopKeyIntent` decides before the slides move. A native control, a contenteditable region, an ARIA widget role that owns Space or an arrow, and any node inside one keep the key, so a button's own activation is no longer swallowed and an open select keeps its arrows. `preventDefault` runs only when the slides act. The listener stays on `window` so Space still advances from `body`; a link stays navigable because Space does not activate one. Not clicked: ports 3001 and 8000 did not answer |
| PB-022 · Actor–Method as default Process UX | 2026-08-17 — unified `/process` (Steps default + editable BPMN); Steps→BPMN write; `seed-from-process`; `/process-model` redirect |
| PB-033 · Playwright Actor–Method process path | 2026-08-17 — `e2e/process-actor-method.spec.ts`; demo/reality flows open BPMN tab when tagging |
| PB-118 · Ports and URLs were hardcoded in source | 2026-12-09 — `9694019`, under its own record `.agent-rfc/designs/pb-118-endpoints-config.md`. One home: `apps/web/config/endpoints.json`, read through `apps/web/lib/config/endpoints.ts` and `services/api/endpoints.py`. **Precedence: a non-empty environment variable, then the file, then an error naming the key** — no literal fallback survives, and two sweeps fail if one returns. Every literal the row measured on `afa4de8` is gone: `playwright.config.ts:23,41,54,61,70,76`, `e2e/lib/keycloak.ts:3,5,6`, `e2e/p0-scope-gates.spec.ts:10`, `e2e/reality-scoped-edit.spec.ts:64,76,92,108`, `e2e/lib/demo-recording-flow.ts:248,323`, `lib/api/backend.ts:13`, `lib/mock/process-store.ts:76`, `lib/auth/oidc.ts:10`, `lib/auth/token-cookies.ts:59`, `app/api/auth/token/route.ts:7`, `services/api/fuseki_client.py:10`, `docker-compose.yml:5,16,26,28,39,44`. **The file sits inside `apps/web/` because it must**: Next resolves no module outside its project root, inferred from the only lockfile (`apps/web/package-lock.json`); a repo-root `config/` passed `tsc` and 204 node tests and the app could not boot (the edge bundle died on `middleware.ts`), and `turbopack.root` at the repo root was measured and rejected — 17,797 files into the watch set. **The immediate cost it removed:** port 8001 is held by another project's container, and `profiles.e2eAuthRequired.api` is now 8002, so `npx playwright test --project=chromium` starts instead of dying on a 120s webServer timeout — that suite had never run once on this machine. Evidence: 18 tests added (`lib/config/endpoints.test.ts` 9, `tests/test_endpoints_config.py` 9), 29 mutations all confirmed to change the file first and none surviving, two of which (M12, M25) found real holes in the sweeps; Unit 204 pass / 0 fail, tsc 38 / 38, eslint 543 / 543 all exit 0; API suite 421 passed. Not the same ladder as **PB-106** (policy flags across `.env` and `tenant.yaml`), which stays open |
| PB-119 · Credentials were literals in code, in images and in config files | 2026-12-09 — `e467320`, under its own record `.agent-rfc/designs/pb-119-credentials-from-env.md`. Every credential now comes from the environment and **none has a default in source, image or compose**: unset, `docker compose up` fails with the variable named (`${VAR:?…}`) and the API raises naming it. `.env` is gitignored and `.env.example` names the ten required variables — `FUSEKI_USER`, `FUSEKI_PASSWORD`, `OTS_DB_USER`, `OTS_DB_PASSWORD`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `KEYCLOAK_ADMIN_USER`, `KEYCLOAK_ADMIN_PASSWORD`, `OTS_E2E_SSO_PASSWORD_ALEX`, `OTS_E2E_SSO_PASSWORD_JORDAN`. Each site the row measured on `afa4de8` is cleared: `services/api/Dockerfile:14`'s baked `ENV FUSEKI_PASSWORD=admin`, `docker-compose.yml:8,18,31,46,47,50`, `playwright.config.ts:53,56,57,73,78,79`, `services/api/db.py:34`, `services/api/migrations/env.py:29`, `e2e/sso-login.spec.ts:21,31`, `e2e/sso-required.spec.ts:23,44,75,124,144,158`. `OTS_DATABASE_URL` — both endpoint and secret, which is why PB-118 left it alone — is composed from the configured host and port plus environment credentials. `services/api/main.py:15` loads `.env` before importing `db` or `fuseki_client`, and `tests/conftest.py` loads the same file so the suite sees what the app sees; CI's step `env:` still wins, because `load_dotenv` does not override. Evidence: 17 tests added (`tests/test_credentials_from_env.py` 12, `lib/config/credentials.test.ts` 4, plus `test_postgres_url.py`'s no-credential case), 21 mutations all confirmed to change the file first and none surviving — one first attempt (M13) “survived” because the mutation was too weak and is recorded as such; Unit 207 pass / 0 fail, tsc 38 / 38, eslint 14 / 543 all exit 0; API suite 432 passed; `docker compose config` resolves every interpolation from the local `.env`. **Two sites it could not finish honestly are carried on PB-121, still Open** — the CI service containers (an unset `${{ secrets.* }}` expands to an empty string and would break a CI that has never run, so the owner must create the secrets first) and `infra/keycloak/ots-realm.json` (realm import does not interpolate env vars, and :8081 is held by an unrelated process). Both are pinned by assertions that fail if they silently change |
| PB-122 · The header's Enterprise functions directory destroyed the whole screen | 2026-12-09 — `a0151c1`, under its own record `.agent-rfc/designs/pb-122-function-directory-menu.md`, after `9232d48` corrected the row's first framing (“step 3 fails for a Cross-industry engagement” was wrong — the route renders perfectly until the button is clicked). Cause, read off the console: `Base UI: MenuGroupContext is missing. Menu group parts must be used within <Menu.Group> or <Menu.RadioGroup>`, thrown by `<MenuGroupLabel>` and caught by `<ErrorBoundaryHandler>`; `components/shell/function-directory-popover.tsx:53-56` rendered `DropdownMenuLabel` — Base UI's `MenuPrimitive.GroupLabel` (`components/ui/dropdown-menu.tsx:56-71`) — as a direct child of `DropdownMenuContent` with no `DropdownMenuGroup` (`:52-54`) around it. Engagement- and page-independent: reproduced on `eng-cd10b4c9` (generic) and `eng-513f58ab` (telecom), and the error boundary replaced the entire screen, header and wizard included. Fixed by wrapping the label in `DropdownMenuGroup`. Also fixed with it: `e2e/seed-promote.spec.ts`'s stale “first text-bearing button” locator, which had been selecting the header's Functions control rather than a tree concept ever since the header gained it — measured in the live DOM, which lists `Functions10`, `consultant`, `Validate data model`, `Technical details (data service)` before the first concept. Evidence: 3 tests added (`lib/ui/menu-group-label.test.ts`), 7 mutations all confirmed to change the file first and none surviving; the menu opened in a real browser on the engagement that crashed — label, ten functions and footer link render, page intact; Unit 210 pass / 0 fail, tsc 38 / 38, eslint 14 / 543 all exit 0; `seed-promote` **passes in 22.2s**, having been a 5-minute timeout. Found by the e2e suite plan S14 repaired — the first defect that suite has been able to find on this machine |
| PB-125 · Promote to engagement seeds could do nothing, silently | 2026-12-10 — in the commit that carries this row (its own sha cannot be cited from inside it), under its own record `.agent-rfc/designs/pb-125-silent-promote.md`. **The row's filed mechanism was wrong and the record says so.** It blamed the silent early return at `ontology-workspace.tsx:377-379`; the reproduced run's Playwright trace shows `POST .../o2c/seeds/promote` **sent** at 13:43:27.430 with status **-1** — never completed — so the handler ran past that guard. Measured without a browser: `curl` to the same endpoint returned `000` after **120.1s** and again after **100.0s**, while idle and warm it answers **200 in 3.0s**; every step of the path run out-of-process is fast and correct, and the hung runs' writes did land. The cause was `resolve_concept_exact_match` scanning all **17** thesauri in sorted order with `schema` **16th**, uploading **12.9 MB** of TTL at up to **60s** an upload (`fuseki_client.py:155`) to answer a lookup in a **1,091-byte** graph — plus a UI whose only way to report an unanswered request was silence. Fixed in two halves: the framework is now read off the concept URI (cold **7.4s → 0.2s**, warm **2.1s → 0.0s**, with the full scan kept as the fallback and the one data property it rests on pinned by a test over all 17 TTLs), and the four thesaurus actions go through one runner where no exit is silent — the guards say what is missing and an unanswered request says so at 8 seconds without claiming failure. `e2e/seed-promote.spec.ts`: **1 failed (45.9s) → 1 passed (17.6s)**, spec unchanged. API suite 450 → **458**; unit 222 → **233**; tsc 38, eslint 14 errors, both unmoved. 64 mutations, all fired. Residue filed, not absorbed: **PB-126** and **PB-127** |
| PB-127 · One banner slot held three kinds of news, and Demote guessed which concept it meant | 2026-12-10 — in the commit that carries this row, under its own record `.agent-rfc/designs/pb-127-one-slot-three-meanings.md`. Three defects, one mistake: a control or a message saying one thing while it knew another. **(1)** `ontology-workspace.tsx` kept a single `banner` that both the consultant's actions and the drafting agent wrote to, so `Promoted seed for …` could be replaced by a background failure arriving ~25s after the page settled — the collision that made a spec fail while the promote had succeeded, declared in the 2026-12-10 handoff § 5.4. Now two slots by author, the background one naming its author through `StatusBanner`'s own `title`, and neither able to overwrite the other. **(2)** `thesaurus-panel.tsx:133` read the class-level `equivalentSeeds.length > 0` per concept, so one promoted concept showed `Demote` on every promotable row of the class and `Promote` on none, and the click then sent a concept URI that was never promoted. The panel could not fix it alone — it holds concept URIs and seed IRIs with nothing relating them — so `enrich_equivalent_seeds` now emits `promotedConcepts`, the pairing it already computed and discarded, set on every class on every path including both early returns, and the panel asks per concept with a real third state for "the server did not say" instead of guessing. **(3)** PB-125 gave four of eleven handlers a deadline notice; the seven other quick writes now have one too, over the same sentence. `handleDraftLinksWithAi` is deliberately excluded and the record says why: it measured **195.3s** with PB-124's local model, so an eight-second notice would be noise and a two-hundred-second one would be a number invented from one run — naming it needs PB-103's latency data. Measured: API suite 458 → **467**, unit 233 → **243**, tsc **38** and eslint **14 errors** both unmoved, ruff clean, `kg check` green at 439 files. **49 mutations, all fired** (41 assertion-side, 8 source-side). `e2e/seed-promote.spec.ts` passes unchanged — it is the assertion that would have caught the pairing being wrong |
| PB-128 · The e2e waits were written against a model that failed instantly | 2026-12-12 — in the commit that carries this row, under its own record `.agent-rfc/designs/pb-128-e2e-waits-for-a-working-model.md`. Thirty bare literals across nine files (twenty-one `30_000`, plus `90_000`, `120_000`, `60_000`, `15_000`) became five named budgets in `apps/web/lib/testing/budgets.ts`, each carrying the measurement that set it, and a test sweeps every `.ts` under `apps/web/e2e` so none can come back. **Only `MODEL_STEP` moved** — 120s → 300s against a measured **206.2s** for `POST /agents/{eng}/draft-initiatives` (`200`, `source: heuristic+ollama`, `qwen3:4b`) and 195.3s for `draft-ontology-links`; `UI_SETTLE`, `API_WRITE` and `BASELINE_LOAD` keep the suite's existing values, because raising a budget makes a slower product pass. The per-test timeout is now `testTimeoutFor(modelSteps)`; the config keeps `testTimeoutFor(0)` so a spec with no model step still fails fast, and only the two specs that call `runDemoRecordingFlow` raise their own to 900s. `runDemoRecordingFlow` refuses to start if its caller's timeout cannot cover the model steps it is about to take — **proved to fire in 767ms** with the message naming the line to add. Unit 243 → **254**, tsc **38** and eslint **14 errors** unmoved; **46 mutations, all fired**. **It did not make the journey green, and the record says so.** Before: `demo-script` failed at 2.5m on the config's inherited **15s** waiting for a concept-map banner. After: it fails at 2.0m on an **unchanged 90s** waiting for the ontology page to finish loading — a different wall, and the trace says why: a 79-second model-backed `gaps/analyze` makes an unrelated `progress` GET take **40.8s** against 1.5s idle. That is **PB-130**, filed rather than papered over with a larger number. **PB-129** records the trade this whole slice is downstream of: a deterministic stub for e2e |
