# Ontology-Teleology Studio — Product Backlog

**Purpose:** Remaining (open) product work.  
**Completed work:** [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md)

---

## Governance (mandatory)

1. **Open items only** live in this file.
2. When an item is **completed**, move it from **this file → [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md)**  
   (record completion date + short evidence).  
   Do **not** move archive → backlog.
3. Prefer small, testable IDs (`PB-###`). Update status in place while in progress; move only when done.
4. Design detail may still live under `docs/superpowers/specs/`; this file is the product queue.

---

## Priority bands

| Band | Meaning |
|------|---------|
| **P0** | Blocks demos / production-like use |
| **P1** | Core product objective / high user value |
| **P2** | Quality, depth, polish |
| **P3** | Post-v1 / research |

---

## Working tree — 2026-11-23

Landed on local `main` after `2a84204` (AgentSmith 3.0.0: no vendored `runtime/` or `scripts/`). Stash `pre-ff wizard tenant tree` still holds the pre-fast-forward copy. `.claude/launch.json` stays uncommitted (this machine's absolute path). `.agent-rfc/designs/agentsmith-2-0-upgrade.md` stays untracked: its pillars are still TODO, so it is not a design the gate can use.

Wizard steps 1–6 each have a design and a review whose last pass is findings 0. Step 6 pass 4 checked the two leftovers from pass 3: a new heuristic sentence uses the client label, and Accept sits in the scrolling main, clear of the footer. An accepted row keeps the sentence it was stored with. `test_tenant_id.py` reads `services.templates.tracing`. It does not import `runtime`. Missing `tenant.id` still returns None (PB-107). Delete logs a Fuseki clear failure and still does not clear seed or custom graphs (PB-064).

**Wizard.** Steps 1–6 are implemented in this tree. Designs: `.agent-rfc/designs/wizard-step1-scope-directory.md` through `wizard-step6-initiatives.md`. The shell is a 7-step stepper plus `WizardFooter`. `app-sidebar.tsx` and `stream-grid.tsx` are deleted here. Step 7 is not built (`PB-105`). Continue on Step 6 opens `/engagements/[id]/review` ("Review and approve").

**Step 6 browser, 2026-11-23.** Opened on `eng-66d8348d` (six processes, including custom Claims Intake) and `eng-494121e3` (one process). The first load crashed: `InitiativesWorkspace` read `visible` before that value existed. That order is fixed. Later the same day: a new draft's sentence says Claims Intake, and Accept is inside the scrolling main. Pass 4 findings 0. The accepted row from before that fix still shows the raw id. Web unit tests: 112 passed. Step API tests 1–6: 30 passed.

**Tenant.** `.agenticframework/tenant.yaml` has `tenant.id` `aqlaar-teleology-studio`, `tenant.name` the same string, `tenant.owner` `bobbyaqlaar@gmail.com`. A missing name or owner raises. `ENVIRONMENT` stays in `.env`. `AGENT_OWNER_ID` is removed from the five workflows that set it. `test_tenant_id.py` imports `services.templates.tracing`.

**Commit gate.** Steps 1–6 were committed with their designs and reviews. Pass 3 of the Step 6 review is not the voucher. Pass 4 is.

**Re-checked 2026-11-25.** `PB-053` and `PB-071` do not do the old thing on this stepper. `PB-052` still does: the stepper and the footer use the first loaded stream, not the stream in the URL. The pages were not clicked. The web on port 3001 and the API on port 8000 did not answer.

**Publish order, accepted 2026-11-23.** Track A, in order: land the tree; `PB-070` stop the false deploy together with `PB-050` and `PB-101`; `PB-049`, then `PB-047`, then `PB-048`; `PB-100`; `PB-070` one-tenant runbook, including `/health` not reporting ok when Postgres is down; `PB-104` T3 only. `PB-001` is not in this gate. Multi-tenant hosting stays `PB-043`.

2026-11-25: the PB-070 runbook and `/health` check are in OPERATIONS §2.5. The row is archived. Startup still continues after a logged init failure. That log is not healthy. PB-104 T3's governance steps already have no `continue-on-error` and no `|| true`. Local `kg check` and `rules check` still exit 1. GitHub has not run this `main`.

2026-12-05: **PB-116 is closed and archived.** `ruff format --check .` — the blocking
step at `.github/workflows/ci-python-fastapi.yml:88`, which had never executed because
GitHub rejected that workflow whole until `88868ae` — named three files on `126db54`.
They are formatted, the token streams are unchanged, and the repository now reads
`163 files already formatted`, exit 0. That removes the API workflow's first failure on
a push; it does not make anything green, because this `main` is still unpushed.

2026-12-05: **PB-117 is closed and archived.** The sign-off screen crashed on an
engagement with a custom stream, and the error boundary reported that client crash as
an API outage while every request returned 200. Both are fixed. The row's "34 sites"
is **corrected**: most were already guarded, and the real class is the **seven** TS7053
errors `tsc` reports — all now cleared, so `ci-baseline.json` falls 45 → 38. The crash
had been inside PB-113's count since S5, which is the lesson worth keeping: a checker
whose output is a number is not a warning anyone reads.

The 2026-09-15 "Historical order" below is not this plan.

---

## P0 — Environment & connectors

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-111 | Carry `element_meta`, OWL `linkedBpmnElements` and element comments across a BPMN regeneration by an old→new id map | Open | 2026-12-05, `docs/UI_REVIEW_2026-12-04.md` F2 (CRITICAL). `process_model_router.py:573,605,627` call `_persist_generated_bpmn`, which regenerates the diagram through `linear_bpmn.py:38-102` and renumbers every element (`Task_*` → `Step_step-*`). Anything keyed by the old element id — `element_meta` connector data, the ontology's `linkedBpmnElements`, element comments — is orphaned, so work captured in a live room is lost silently on the next step edit. Plan S11 only stops the Steps tab from flattening a diagram it cannot represent; the id carry-across is this row, and `data/baselines/**` holds a *different* projection of the same process (`bpmn_utils.py:40-45`), so a migration must not regenerate one against the other's shape. Needs its own design record; see `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` S11 and P14. **2026-12-06, S11 landed the containment half only:** a step edit is now REFUSED when the stored diagram holds anything a straight line cannot represent (`bpmn_non_representable_nodes` in `process_model_router.py`, surfaced as `stepsEditable` / `stepsBlockedReason`), so the orphaning no longer happens by accident from the Steps tab. **Nothing is carried across and nothing is recovered — this row is unchanged in scope.** Two corrections from building it: the renumbering is `Task_7_2_1` → `Step_step_a7f3`, not `Step_step-*` (`_safe` replaces the hyphen too, `process_model_bpmn.py:13-14`), and the ids are DETERMINISTIC from the step id, so an ordinary edit orphans only what the generator never emits — a baseline load, whose ids are `Task_*`, orphans everything. Also added to this row: **the two seed buttons still flatten.** `seed_from_process` (`:844`) and `seed_from_baseline` (`:800`) both run `_seed_from_tasks` → `_persist_generated_bpmn` (`:793`). S11 disables Seed from baseline on a blocked diagram but deliberately leaves "Replace steps from diagram" open, because it is also the only way to resync steps after editing the diagram — stranding a gateway diagram is a product decision, not a fix. S9's confirm dialog on that button warns about deleted step capture and says nothing about the diagram; correcting that wording belongs here |
| PB-001 | Set live Salesforce / Jira credentials in `.env` | Open | Operator action when accounts exist — see `.env.example` + OPERATIONS §2.2; connect returns 503 until set |
| PB-047 | Per-engagement access control + participant management | Fixed on local main | Review 2026-09-15 (R-01). 2026-11-23: list and every engagement route allow only a participant `userId`. A missing row and a non-member are 404. Create stores the caller. A consultant participant can add or replace consultant/stakeholder and cannot remove the last person. `functionUnits` is stored and not enforced (PB-048). No screen for that write. Administrator is not a bypass (PB-080). An existing database keeps the old seed ids |
| PB-048 | Stakeholder function-unit scope comes from a client header, even under SSO; no UI to set it | Fixed on local main | Review 2026-09-15 (R-02). 2026-11-23: `X-OTS-Function-Units` is ignored. The engagement gate copies `functionUnits` from the matching participant, or an empty list when the request names no engagement. The client no longer defaults to finance/operations or sends the header. An engagement page loads the matching participant's units. There is still no screen that edits them; the PB-047 participant API is the write |
| PB-049 | SSO role mapping fails open (no OTS role → consultant); JWT audience unchecked | Fixed on local main | Review 2026-09-15 (R-03). 2026-11-23: realm roles that count are administrator, then stakeholder, then consultant. A token with none of them is HTTP 401 on the API and a thrown error in the web session builder. Audience is `OTS_OIDC_AUDIENCE`, default `ots-web`; an empty setting still checks `ots-web`. The demo header channel still defaults to consultant. Administrator is named and does not gain consultant edit or stakeholder approve (PB-080). A Keycloak already imported from the old realm keeps `aud=account` until the realm is reimported |
| PB-050 | CI red on `main`: ruff, security harness, API tests pinned to the local compose DB | Fixed on local main | Review 2026-09-15 (R-04). 2026-11-23: ruff and the API database job are in `59ac556`. The security check passes locally once the owner register and agency file are committed (PB-101). GitHub has not run this `main`. This row does not call a GitHub job green |
| PB-082 | Template artefacts don't represent what stakeholders review: "process" is a linear APQC activity list, "ontology"/knowledge graph are the same activities | In progress — S2 built 2026-09-15 (13 APQC packs re-parsed from `ReferenceDocs`, 60/60 streams equal committed baselines; review `.agent-rfc/reviews/template-component-model-s2.md`). S1 built 2026-09-15 (tables, OTTR pattern catalog, axioms, projector, `ots-templates` CLI; review `.agent-rfc/reviews/template-component-model-s1.md`) | Design review 2026-09-15 (D-01). Blocks credible stakeholder demos: P2P opens with "Define manufacturing goals" and chains 95 activities with no decisions or handoffs; the ontology has 115 activity classes and one property (`precedes`), no business entities. PO 2026-09-15: build templates first as Postgres components (OTTR patterns, clone with lineage), re-using APQC capability maps + MIT patterns (VDI 3682, ISO 22400-2, DIN EN 62264-2, IOF). Approach note accepted 2026-09-15 (curator = Administrator + named template-curator consultants; IOF alignment in v1; APQC order becomes a sequence hint, linear chain dropped): `docs/superpowers/specs/2026-09-15-template-component-model-design.md`. Next: S1 design doc |

---

## P1 — Product features

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-108 | Engagement-scoped application and platform inventory (name, owner, bought/built, age), and `replaces` on `Initiative` | Open | 2026-12-05, `docs/UI_REVIEW_2026-12-04.md` F4 (CRITICAL). Journey step 5 is meant to propose replacing applications that do not serve the teleology, but there is nowhere to record one. `apps/web/lib/constants/systems.ts:7-25` is a fixed list of connector source systems, not an engagement's estate, and `InitiativeRow` has no field naming what an initiative replaces. Without this the portfolio cannot say "build this instead of that", which is the engagement's money output. Sized **L** in `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`; needs its own design record |
| PB-109 | Asset-level teleology verdict (`serves` / `partly` / `does not serve` + why), read by the step-5 ranking | Open | 2026-12-05, `docs/UI_REVIEW_2026-12-04.md` F5 (CRITICAL). Teleology today is tested against processes and function units only; no app, platform or data asset carries a verdict against the stated purpose, so step 4 cannot answer "does this serve it?" for the things step 5 would replace. **Blocked on PB-108** — there is nothing to judge until the inventory exists. Sized **L** in `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`; needs its own design record. **Carry into that record (2026-12-06, `3b962aa`):** plan S8 step 5 — one docstring line on `_score_unit` (`services/api/alignment_router.py:122-155`) saying the total is capture coverage and that the purpose verdict is PB-109. It did not land with S8: the file is gated (`services/**`) and outside `.agent-rfc/designs/workshop-journey-remediation.md`'s scope globs, and a record of its own for one comment with no behaviour was not worth the ceremony. The screens already say it — S8 renamed them to "Capture completeness" — so this is the server-side half only. Declared under `Not done, declared` in `.agent-rfc/reviews/workshop-journey-remediation.md` § Sign-off |
| PB-110 | Manual initiative authoring and editing: `POST`/`PATCH` on `InitiativeRow`, a "New initiative" control, inline edit | Open | 2026-12-05, `docs/UI_REVIEW_2026-12-04.md` F6 (CRITICAL). The initiative portfolio is **AI-draft-only**: a consultant cannot write or amend an initiative the room just agreed on, so an LLM outage or a bad draft stops the engagement's final artefact. The reversible half is closed by plan S10 — **landed 2026-12-06**: an accepted card now offers "Return to draft" and a dismissed one "Restore", where before both controls disappeared the moment a card left draft; the API needed no change, since `set_initiative_status` validates against `OPTION_STATUSES` (`solutions_router.py:237`), which has always held `draft`. This row is the authoring-and-undo surface that remains, and it is the declared `gap` behind P16 in `.agent-rfc/designs/workshop-journey-remediation.md`. Overlaps PB-061's owner decision on a mandatory rejection reason — do not duplicate that row |
| PB-052 | Stream context lost when moving between Process ↔ Ontology ↔ stepper | Open | Review 2026-09-15 (R-06). 2026-11-25: the sidebar is gone, and the stream tabs follow the URL. The stepper and the wizard footer do not. Process and ontology pages pass `firstLoadedStream(engagement) ?? streamType`. When O2C is loaded ahead of P2P, the P2P page's Current Flow and Data Model links open O2C. Not closed |
| PB-054 | Two-gate review journey: Gate 1 after current-state discovery, Gate 2 after initiatives | Open | Review 2026-09-15 (R-08). PO decision 2026-09-15: review is two-fold. Nav, stepper, submit actions and review queue restructure around the two gates. PO round 4: consultant self-approves each gate (incl. cross-stream initiatives), recording per-stream "who approved" attestation + remarks |
| PB-056 | Versioned approvals: snapshot on approve; later edits open a new draft version | Open | Review 2026-09-15 (R-10). PO decision 2026-09-15. Also: approval status accepts any string / transition. Who-approves rules unchanged |
| PB-059 | Engagement contract records + status, updated by the consultant | Open | Review 2026-09-15 (R-13). PO decisions 2026-09-15: status = contract with customer/department; consultant-editable; completed/cancelled are read-only until set to "Re-draft"; contract start/end dates + reference captured; a restart from draft starts a new contract record |
| PB-080 | Administrator (super-user) role: platform-level, can update anything | Open | PO decision 2026-09-15 (round 4). Also curates template + binding packs, alongside named template-curator consultants (PB-082). Third IdP role; may edit read-only (completed/cancelled) engagements, participants, contracts, approvals; every action audit-logged (PB-081); never a role-mapping default (PB-049) |
| PB-081 | Audit coverage for governance actions | Open | PO decision 2026-09-15 (round 4). Log: approval attestations (consultant actor + named per-stream approver + remarks), administrator actions, contract status changes + new contract records, participant/scope changes, version creation, failed agent runs, graph initialisation (R-32). Show in audit UI, CSV and PDF |
| PB-083 | Enterprise-system validation: separate the adapter layer from a validation layer (semantic matching) and a triage ground | Open | Design review 2026-09-15 (D-15). Today one router mixes adapter calls, exact-id matching and apply; no semantic match, no triage, raw sample values written into process metadata. Target architecture in the design review section. PO 2026-09-15: v1 covers schema, event logs (process checks) and KPIs (goals), with redacted sample records; system APIs are **optional** — see PB-096. 2026-11-25: architecture recorded in `.agent-rfc/designs/pb-083-evidence-architecture.md` (design only, no code, unlocks nothing). It sets the four layers, the versioned Evidence v1 seam, and a slice order; triage acceptance is blocked on PB-056, PB-061 and PB-081, and semantic matching on an LLM routing home (PB-077 / PB-101). 2026-11-26: slice 1 of that order is built against PB-096 — contract, store, one file adapter, deterministic conformance, read-only. The record's claim that slice 1 would let apply stop re-calling the system is corrected there: that needs the Salesforce and Jira adapters on Evidence v1, which is slice 3. 2026-12-04: slice 3 built (`.agent-rfc/designs/pb-083-evidence-slice-3.md`) — Salesforce and Jira are evidence adapters emitting Evidence v1 (`1.2` adds `example_value` to a schema field); `SAMPLERS` is deleted, so nothing reads a client system without storing a snapshot with provenance. Preview extracts, stores and matches; apply reads that snapshot by id and calls no system, which closes both costs PB-084 accepted — one live call per import, and the values written are the ones the consultant saw. SOQL is built only from names `describe` returned, which is the schema-discovery allowlist D-16 asked for; Jira's JQL is a constant. `stream_type` still required for an extract. Migration `s130a3b4c5d6`, run up, down and up. **Neither adapter has run against a real org or site** (no credentials, PB-001), so the 25 adapter tests pin the request made and the handling of a response, not the vendor's behaviour. Still open: picklist and status values, status transitions as an event log, a retention/PII policy for stored example values, and the fixed `DEFAULT_OBJECTS` list. Row stays open for slices 4–6 |
| PB-086 | Structured stakeholder corrections on any artefact, attributed, with a triage → change loop | Open | Design review 2026-09-15 (D-05, D-06). Today: free-text comments on BPMN steps only (`targetType: "bpmn_element"` everywhere); "resolve" doesn't link to a change |
| PB-087 | Provenance + template-vs-enterprise status on every element (template / confirmed / changed / added / not applicable / system-evidenced / AI-suggested) | Open | Design review 2026-09-15 (D-07) |
| PB-088 | Presenter mode: overview → zoom, diagram context, capture on every slide, Ask follows the slide | Open | Design review 2026-09-15 (D-04, D-12) |
| PB-089 | Two vocabularies: business language on stakeholder-facing screens, technical terms only in consultant authoring | Open | Design review 2026-09-15 (D-03). Absorbs PB-079 jargon list |
| PB-090 | Teleology as objectives → measures → targets, capturable in the workshop | Open | Design review 2026-09-15 (D-11). Today goals/gaps/ambitions are free-text lists; the workshop teleology slide is read-only |
| PB-091 | Process authoring defaults: readable diagram/outline first, named lanes, Actor–Method as an advanced view | Open | Design review 2026-09-15 (D-09) |
| PB-105 | Wizard Step 7: Sign-Off & Handoff | Open | Deferred in `.agent-rfc/designs/wizard-step1-scope-directory.md` as `wizard-step7-handoff`. Steps 1–6 are in the uncommitted tree. Step 6 browser pass 2026-11-23: Continue opens `/engagements/[id]/review` ("Review and approve"). Canonical id `handoff`, route not built. **2026-12-06, plan S12 landed the naming and the gate, NOT the route.** The stepper named step 7 for a sign-off and handoff package that does not exist, and it was the one step enabled unconditionally alongside step 1, so it was reachable from an engagement with no scope at all. Both are fixed: the chip now gates on `scopeReady` through `isWizardStepReachable` (`apps/web/lib/constants/navigation.ts`), and the words on screen match the screen — the route is still `/engagements/[id]/review` and the screen is still a review queue. **The `handoff` step key is unchanged and stays canonical.** WHEN THIS ROW IS BUILT, restore exactly three strings in `apps/web/lib/constants/navigation.ts`: step 7 `label` to `Sign-Off & Handoff`, step 7 `shortLabel` to `Sign-Off`, and step 6 `continueLabel` to `Continue to Sign-Off`; then set the review page's `title` to match whatever step 7's label becomes, because `apps/web/lib/nav-truth.test.ts` pins the two equal and the suite fails if they drift. The code comment at step 7's entry points here rather than spelling those strings out, so S12's done-when grep over that file stays satisfiable |

---

## P2 — Quality & platform

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-112 | Decision-rights capture on the actor/role record, surfaced in step 1 and on the presenter step slide | Open | 2026-12-05, `docs/UI_REVIEW_2026-12-04.md` §5.2. The brief's step 1 asks for people, roles **and decision rights**; roles are captured and decision rights are not, so a live room cannot settle who may approve a change to a process it is looking at. Sized **L** in `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`; needs its own design record |
| PB-113 | Frontend type and lint residue: the counts plan S5 ratchets but does not zero | Open | 2026-12-05. Measured on `cc6f513`: `cd apps/web && npx tsc --noEmit` → **45 errors / 21 files**; `cd apps/web && npm run lint` → **9256 problems: 543 errors, 8713 warnings**; 1 error and 207 warnings are `--fix`-able. Plan S5 commits `apps/web/ci-baseline.json` and fails CI when either count **rises**, because a gate demanding zero would be red on arrival and switched off within a day. This row is the backlog of getting the counts to zero; the baseline may only ever be lowered, and a slice that raises it is mis-scoped. Recorded in `docs/review-levers.md` § Repo gates |
| PB-114 | Gate invariants that are AgentSmith-side and cannot be built from this repository | Open | 2026-12-05. Four of the five invariants asked for on 2026-12-04 belong to the framework, not here: the generated GitHub-expression sweep over its own expression library, the 11 × 9 change/commit-shape matrix against the real hook, the tagless one-commit verification tree (`scripts/ci_tree.py`), and the rule that every CHANGELOG bullet names a test the gate can find. `git ls-files scripts/` returns **0** — framework 3.0.0 de-vendored `scripts/`, and the gate is installed from `setup-agentsmith@v3.0.0` — so the code they would gate is not in this tree. **Blocked by the owner decision of 2026-09-17** at `.agent-rfc/designs/governance-enforcement-tenant.md:20` ("no further AgentSmith work. G2–G7 are paused"). The fifth, "rebuild don't add", is closed here: `kg check` compares the committed graph against a build from nothing. This row is the declared `gap` behind P13 in `.agent-rfc/designs/workshop-journey-remediation.md`; **do not build a partial version in this repo** |
| PB-061 | Mandatory rejection reason; confirmation on Reject / Dismiss / Demote / Apply-edit; AI drafts not pre-gated | Open | Review 2026-09-15 (R-15). PO decision 2026-09-15: reason mandatory. Proposed form: required category + required free text — confirm. **2026-12-06, plan S10 (`.agent-rfc/designs/workshop-journey-remediation.md`):** the **confirmation** landed for Dismiss on the initiative portfolio — the control opens a dialog that names the initiative and says what dismissing costs, and the write moved out of the click handler so only the dialog can reach it. **The mandatory reason did NOT land, and this row stays Open for it.** The owner's decided form (required category plus required free text, item 4 at :464 below) needs a reason field that `set_initiative_status` (`services/api/solutions_router.py:231`) does not have and that no endpoint accepts; S10 invented none. Still unconfirmed elsewhere: Reject, Demote and Apply-edit. Two honesty defects on the same router, found while verifying S10 and out of its scope, belong with that work: `require_consultant`'s 403 reads "Only consultants may accept or dismiss initiatives" (a return to draft is neither), and `record_audit` writes `action="initiative.draft"` for a restore |
| PB-065 | API startup still serves after Postgres or Fuseki init fails | Open | Review 2026-09-15 (R-19). 2026-11-25: `/health` returns 503 when Postgres is down or not measured (PB-070). Fuseki down with Postgres up is HTTP 200 `degraded`, not `ok`. Startup still logs and continues. That log is not a health result |
| PB-066 | Docs drift (SPECS, UserManual, README, CD workflow pointers) | Open | Review 2026-09-15 (R-20). Includes UserManual approval wording (PO: current approval behaviour intended) |
| PB-067 | Backlog/archive discipline: shipped UI slices + open critical-review items untracked | Open | Review 2026-09-15 (R-21) |
| PB-068 | Redundant artefacts (unused deps, dead branches, mock module in prod path) | Open | Review 2026-09-15 (R-22) |
| PB-069 | Web unit tests assert source text instead of behaviour; no rendered nav tests | Open | Review 2026-09-15 (R-23) |
| PB-077 | OTS-specific evals for the gap-bridge and initiative agents (replace generic AgentSmith fixtures) | Open | Walkthrough 2026-09-15 (R-33). PO decision 2026-09-15: evals only for LLM agents that find teleology↔current-state gaps and recommend AI initiatives. Today's green eval jobs run 3 generic coding cases. PO: all LLM agents route via tenant-editable `runtime/models.yaml`; `llm.py` chain retired — decisions rounds 3–4 |
| PB-078 | Engagement list: no search/filter/archive; E2E runs leave engagements behind | Open | Walkthrough 2026-09-15 (R-31). 61 engagements locally, most "Demo Globex parallel …" |
| PB-079 | Internal jargon on user screens | Open | Walkthrough 2026-09-15 (R-32). "Loading ontology from Fuseki", "template from disk", `urn:ots:…`, raw `generic` slug. Audit gaps moved to PB-081. Fold into PB-089 |
| PB-092 | Knowledge-graph view unreadable at template scale; needs focus + context | Open | Design review 2026-09-15 (D-10). 115 nodes render with overlapping labels |
| PB-093 | Presenter visual design for shared screens: projector-safe theme, large type, labelled controls | Open | Design review 2026-09-15 (D-13). PO 2026-09-15: both in-room projector and remote screen-share |
| PB-094 | Async stakeholder review pack (scoped read + correct, outside the live session) | Open | Design review 2026-09-15 (D-08). PO 2026-09-15: in v1 |
| PB-095 | ServiceNow and SAP adapters on the canonical evidence contract | Open | Design review 2026-09-15 (D-15). After PB-083; Salesforce + Jira exist today |
| PB-096 | Evidence without system APIs: file-based evidence adapters (event-log CSV/XES, KPI spreadsheets, schema/data-dictionary exports, redacted record samples) feeding the same validation + triage | Open | PO 2026-09-15: integration is optional because many consulting engagements get no API access. The validation layer and triage ground must work end-to-end from uploaded files alone. 2026-11-25: file adapters are first-class in `.agent-rfc/designs/pb-083-evidence-architecture.md` — they emit the same Evidence v1 as an API adapter, and slice 1 of that order is the contract, the store and one event-log CSV adapter. 2026-11-26: slice 1 built (`.agent-rfc/designs/pb-096-evidence-slice-1.md`) — Evidence v1 `1.0` carrying the event-log section with provenance in the document; `evidence_snapshots` + `evidence_events` with cascades in model and migration `q110e1d2c3b4`; an event-log CSV adapter that requires case/activity/timestamp, caps bytes and rows, refuses a bad row by number without echoing the cell, and drops the client's real case ids in favour of an opaque `case-N`; deterministic conformance (exact id or normalised label, `matcher: "exact"`, confidence 1.0) where an absent process answers "nothing to compare" rather than every step missing; POST upload (consultant), GET snapshots and GET findings (participant), findings computed on read. **No UI, no triage actions, no semantic matching, no connector change.** Row stays open: XES, KPI spreadsheets, schema exports, redacted samples and triage-from-files are slices 2–5. 2026-12-01: slice 2 built (`.agent-rfc/designs/pb-096-evidence-slice-2.md`) — contract `1.1` adds `metrics`, `schema_fields` and `samples`, and a stored `1.0` snapshot still reads back as `1.0` with the event section only (tested, not asserted). XES fills the same section as the CSV log and reaches the existing matcher unchanged; a `DOCTYPE` is refused before parsing. KPI, data-dictionary and redacted-sample adapters land on one shared tabular reader that slice 1's adapter was refactored onto, with its 17 tests kept. A measured zero is kept, and a blank period or `nullable` stays `None` rather than being guessed. Samples require `redactionDeclared` and are labelled `declared_by_uploader` — nothing inspects a value. `stream_type` is nullable now, because a data dictionary describes the client's systems and not one stream. Findings refuse honestly for a snapshot with no event log or no stream instead of reporting every step missing. New `GET /{id}/{snapshot}` reads a snapshot's sections. Migration `r120f2e3d4c5`, run up, down and up. **Still no UI, no triage actions, no matcher for the new sections** (teleology has no measure with a name, unit or target, so that is slice 4) and **no `.xlsx`** — a spreadsheet is exported to CSV, since `openpyxl` is not a dependency. Row stays open for slices 3–5 |
| PB-097 | maplib (template projector) pulls `fastapi[standard]` incl. `fastapi-cloud-cli` and `sentry-sdk` into the lock | Open | Conformance slice 2026-09-15 also added (PO-approved) `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http` with transitive `opentelemetry-api`, `-proto`, `-exporter-otlp-proto-common`, `-semantic-conventions`, `googleapis-common-protos`, `protobuf`, `requests`. S1 review 2026-09-15 (`minimal-host-dependency`). Not imported or started by OTS. Options: ask upstream for a slim extra, vendor only the maplib wheel without extras, or accept with a lock audit on each maplib bump |
| PB-098 | Pre-existing schema and container drift | Open | S1 review 2026-09-15 (`environment-parity`). `alembic check` on a fresh DB reports model/migration drift on `agent_schedules` FK (no `ondelete` in the model), `engagements.function_units` / `value_streams_config` and `process_steps.*_bindings` nullability. The API `Dockerfile` installs only `requirements.txt` (no `rdflib`, `pyshacl`, `maplib`) and copies only `services/api`, yet the API imports `services.ingest` |
| PB-099 | Ingest caches are git-ignored: S2 capability-map import can't run from a clean clone or CI | Decided 2026-09-15 | PO: S2 **re-parses `ReferenceDocs`** (cross-industry PCF Excel 0.1 s; each industry PDF ~3 s). Telecom: the committed MODA dump has only 83 of ~17k pages, so eTOM can't be rebuilt from committed files — PO chose the committed **APQC Telecom PCF 5.0.2 PDF** (1,649 elements, 13 L1 incl. "Manage and Plan Network"), which needs a new APQC-prefix `streams_telecom` mapping (draft, consultant-reviewed). eTOM may return later as a separate pack if the full MODA export is committed. PO 2026-09-15: Fuseki wiring **moved to S7** (option A — no disruption to live workshop screens). Built in S2. Content follow-up: the telecom draft mapping takes whole L1 categories 3 and 4 for O2C and overlaps P2P/T2R on category 4 — consultant review required before the pack is published |
| PB-100 | Publishing gate for template packs: enforce `draft` status, the per-source licence check, and draft stream mappings | Fixed on local main | S2 review 2026-09-15 (`declared-vs-enforced`). `POST /api/v1/engagements/{id}/packs/{pack_id}/clone` is the clone entry. It returns 409 with every reason that applies: pack is draft, licence is not verified, stream mapping is still a draft. The licence note is not a verification. `licence_verified_at` stays empty. Telecom import sets `mapping_draft` from the `AGENT-GENERATED DRAFT` marker and leaves status `draft`. A pack that passes is 501 `Pack clone is not built`. The route does not write the pack or the engagement. S7, the copy, is not built. GitHub has not run this main |
| PB-102 | Pydantic V2 rule — pre-existing dataclass models outside the template model | Open | Conformance audit 2026-09-15 (`grep-for-siblings`). `services/api/audit.py` `Actor`, `services/ingest/shacl_validate.py` `ShaclViolation`, `services/ingest/industry_agent/agent.py` `IndustryResult`, `services/ingest/thesaurus_dedup.py`. **Trigger:** the next change touching each module converts it, and extends `test_template_models.py`'s AST scan to that path |
| PB-103 | OpenTelemetry for the rest of OTS, and LLM calls through `runtime/llm_gateway.py` | Open | Conformance audit 2026-09-15. Only the template model emits spans; API routers, drafting agents, gap analysis, ingest and the industry agent emit none. `services/api/llm.py` calls OpenRouter/Anthropic directly, bypassing `runtime/llm_gateway.py` (`.cursorrules` §10) and therefore `llm.model_name` / cost spans (connects to PB-077 `models.yaml` routing). Also observed: exported spans land in Phoenix's `default` project, not `tenant.yaml`'s `phoenix_namespace`, because the runtime does not route by namespace — raise upstream |
| PB-104 | Governance enforcement, OTS side (R1–R5): T1–T7 | In progress 2026-09-15 | Decisions and items in § PB-104 scope below. 2026-11-25: T3's governance workflows have no `continue-on-error` and no `|| true`. The fairness eval keeps its opt-in. Local `kg check` exits 1 (stale graph, not committed). Local `rules check` exits 1 against AgentSmith 4.0.1; CI installs the v3.0.0 action. G3 stays a declared gap. GitHub has not run this `main`. AgentSmith-side mechanisms are tracked only in AgentSmith `FIXES_AND_CLEANUP.md` |
| PB-106 | One home per setting: remove the `.env` / `tenant.yaml` / shell ladder | Open | 2026-11-22. Identity no longer uses the ladder. These still do, and `.env` beats `tenant.yaml` when both are set: `budget.monthly_usd_cap` / `AGENT_MONTHLY_USD_CAP` (default 150), `security.prompt_guard` / `PROMPT_GUARD`, `security.input_guardrail` / `INPUT_GUARDRAIL`, `moderation.mode` / `MODERATION_HOOK`, `security.tool_allowlist_strict` / `TOOL_ALLOWLIST_STRICT`, `security.trace_tool_payloads` / `TRACE_TOOL_PAYLOADS`, `security.ip_redaction` / `ENABLE_IP_REDACTION`, `workflow.engine` / `WORKER_BACKEND`. This `tenant.yaml` declares none of them. Policy rows belong in the file. `WORKER_BACKEND` and `ENVIRONMENT` belong in `.env` or the pod env. `WORKER_BACKEND` is in both `.env` and the ConfigMap |
| PB-107 | Template spans omit `tenant.id` when the key is missing | Open | 2026-11-22. `services/templates/tracing.py` `_tenant_id` warns and returns None. `tenant.name` and `tenant.owner` already raise. `resolve_tenant_id` already raises |
| PB-120 | The eslint ratchet counts generated code, and its baseline was set on a polluted tree | Open | 2026-12-09, found while running Playwright for the first time (PB-118). `apps/web/eslint.config.mjs:9-15` ignores `.next/**` but not `.next-sso-required/**`, the dist dir Playwright's fourth webServer builds via `OTS_NEXT_DIST_DIR`. Measured on the PB-118 tree: with that directory present `npm run lint` reports **9256-class** numbers — this run read **591 errors**, 169 of them in one `next-devtools` chunk — and with `rm -rf apps/web/.next-sso-required` it reports **22 problems: 14 errors, 8 warnings across 11 source files**. So the committed `eslint_errors: 543` in `apps/web/ci-baseline.json` was measured on a tree carrying a stale copy of that directory and is ~39x looser than the code; CI has been passing the ratchet trivially. Two gated files fix it — one `globalIgnores` line in `eslint.config.mjs` and the baseline — both outside PB-118's scope globs, so this needs its own design record. It also revises **PB-113**'s headline lint figure: the frontend lint residue is 14 errors, not 543. `tsc` is unaffected: `tsconfig.json` names the generated dirs explicitly and 38 is the clean reading |
| PB-121 | Two credential sites PB-119 could not finish: CI service containers and the Keycloak dev realm | Open | 2026-12-09, declared by PB-119 rather than left silent, and pinned by assertions in `services/api/tests/test_credentials_from_env.py`. **(a)** `.github/workflows/ci-python-fastapi.yml:33-34,46,127-131` holds the throwaway service-container credentials (`test:test`, `admin`). The right source is a repository secret, but an unset `${{ secrets.* }}` expands to an empty string, which would start Postgres with no password and break a CI that **has never run once** on this branch — so the owner must create the secrets before the workflow changes. **(b)** `infra/keycloak/ots-realm.json` ships `alex` and `jordan` with plaintext passwords; Keycloak's realm import does not interpolate environment variables, so the fix is a different bootstrap path (`kcadm` reading `.env`), and port 8081 is held by an unrelated process on this machine, so no replacement could be run before claiming it works. `.env.example` now names `OTS_E2E_SSO_PASSWORD_ALEX` / `_JORDAN`, which the e2e specs read and which must match whatever that realm ends up holding. Also here: `.claude/launch.json:16` carries `ots:ots`, and the handoff holds its working-tree change untouched |
| PB-123 | `ProcessStateModel` has a second, private construction site that sets no write stamp | Open | 2026-12-10, found by plan S15 when `updated_at` was added to the model and the API suite went red at `services/api/agents_router.py:1365` with `ValidationError: updatedAt Field required`. `agents_router.py:1364`'s `_process_state_model` is a private copy of `process_router.py:95`'s `_to_model` — same four fields, same order, no stamp — so a model owned by one router is built by two. S15 shipped the field as `str | None` for that reason alone: every response from `process_router` carries a stamp (`_to_model` reads it off `ProcessStateRow.updated_at`, which is NOT NULL at `db_models.py:96`), while `POST /api/v1/agents/{id}/{stream}/apply-bpmn-edit` returns `updatedAt: null`. Harmless today — `components/process/process-workspace.tsx`'s `handleAcceptStructureProposal` reloads through `processService.load` immediately after and gets a stamped state, and `ProcessState.updatedAt` is optional in TypeScript — but it means one response on the BPMN write path carries no precondition and silently falls back to last-write-wins, which is what S15 exists to stop. Fix: delete the copy and import `_to_model`, or move both onto the model as a classmethod. `services/api/agents_router.py` is outside the seventeen scope globs of `workshop-journey-remediation.md` (checked with `pg._any`, not fnmatch), so this needs its own design record. Small. `single-source-of-truth`, `grep-for-siblings` |
| PB-126 | `alignments.ttl`'s curated `skos:exactMatch` triples are unreachable | Open | 2026-12-10, found by PB-125 while reading the resolve path. `data/thesaurus/alignments.ttl` carries **30** `skos:exactMatch` triples — APQC → eTOM, hand-curated — and declares **zero** `a skos:Concept`. `FusekiClient.resolve_concept_exact_match` (`services/api/fuseki_client.py`) requires `{concept} a skos:Concept` **in the same graph**, so that graph can never satisfy the query and none of those 30 alignments can ever be the seed a promote resolves to. Measured over all 17 TTLs: 29,480 concept declarations, **0 in `alignments.ttl`**, and **0** cross-framework declarations anywhere — which is also why PB-125's framework-first shortcut is behaviour-preserving. Pinned by `services/api/tests/test_thesaurus_resolve.py::test_alignments_exact_matches_are_unreachable_pb_126`, which fails when the data or the query changes. **Which seed an APQC concept should promote to is a product decision, not a code fix** — either `alignments.ttl` gains the declarations, or the query stops demanding them, and the two give different seeds. `declared-vs-enforced`, `fixture-truth` |
| PB-129 | The e2e suite waits on a real language model, and pays 200 seconds a step for it | Open | 2026-12-12, declared by PB-128 rather than decided inside it. PB-124 put the test stack on a local model so that no run can bill a hosted, closed-weights call. The e2e suite therefore waits for real inference: **`draft-initiatives` measured 206.2s** and `draft-ontology-links` **195.3s** with `qwen3:4b`, so PB-128 had to raise `MODEL_STEP` to 300s and give the two specs that call `runDemoRecordingFlow` a **900-second** per-test budget. A deterministic stub — a fixed, schema-valid answer behind `OTS_LLM_PROVIDER=stub` — would satisfy PB-124's actual requirement and turn a 206-second step into a millisecond one, cutting both specs from ~15 minutes of worst case to the journey's own cost. **The trade is real and is the owner's call:** the e2e suite is currently the only place the real `generate_json` path is exercised end to end against a live daemon, so a stub removes the one integration test of PB-124's own wiring unless a separate, narrow live test replaces it. `services/api/tests/test_llm_provider.py` covers the wire but monkeypatches the daemon. `environment-parity`, `test-the-contract` |
| PB-130 | One model call makes every other request on the API wait, by a factor of ~25 | Open — **cause measured; the remedy is the owner's call** | 2026-12-12, found by PB-128 in the `demo-script` trace: `POST gaps/{eng}/o2c/analyze` 79.0s, and a plain `GET …/progress` 40.8s during it against 1.5–1.9s idle. **Measured 2026-12-12** (`.agent-rfc/designs/pb-130-model-call-stalls-api.md`) with four probes a second: the API's event loop (`/openapi.json`), `progress`, and Fuseki and Postgres queried **directly**. During `analyze` the loop never exceeded **0.86s** while `progress` reached **15.7s**, and Fuseki-direct **11.0s** and Postgres-direct **7.1s**. With ollama called **directly and the API idle**, `progress` still reached **22.4s**, Fuseki 8.9s and Postgres 3.7s. Two uvicorn workers made it worse (`progress` max **59.7s**). `llama-server` used 19–41% of 800% CPU (the model is 100% GPU). **Cause: host memory.** 8 GB unified memory; the Docker VM holds 4 GB (Fuseki 2.0 GB of it); the GPU-resident model 3.2 GB; swap 3.8→4.8 GB; ~580k swap-outs in one 114s call; load average 6→30. Every Fuseki and Postgres read pages the VM back in. **Not the event loop, not the pool, not ollama's CPU.** **Landed by this row:** the hosted chain's Anthropic fallback called the synchronous SDK inside `async generate_json` and held the loop for the whole call (a 50 ms ticker ran 0 times in 2.0s). That is production's version of this symptom, from a different cause. It now uses `AsyncAnthropic`, and `services/api/tests/test_llm_event_loop.py` fails if any model path holds the loop for more than half a slow call. **Left open — owner's call, every option a trade:** more host memory; a smaller Docker VM allotment or Fuseki heap; a smaller model or context; ollama `keep_alive: 0` (frees memory between calls, pays a reload on each); ollama on another host; or PB-129's stub. No budget was raised. `failure-mode-visibility`, `environment-parity` |
| PB-131 | Gap analysis throws away the model's whole reply, and says nothing | Open | 2026-12-12, measured by PB-130. `gaps/analyze` returned `source: heuristic` after **341s** and **365s**. Reproduced in-process with the route's own prompt (140 tasks, 13,529 chars): `LlmUnavailable … Unterminated string starting at: line 157 column 18 (char 8958)` after **324.2s**. The reply ran out at `max_tokens=2048`, because `SYSTEM_PROMPT` asks for "at most 6 suggestions" but `GAP_SCHEMA` (`services/api/gaps_router.py:37`) sets **no `maxItems`**. Ollama's schema-constrained decoding therefore lets the model write until the cap, and the truncated JSON is discarded. Then `except LlmUnavailable: pass` (`:240`) swallows it **with no log line**, so five minutes of model time become a heuristic-only answer nobody is told about. Of the six other `generate_json` callers in `agents_router.py`, five answer **502** with the failure named (`:256`, `:535`, `:1010`, `:1241`, `:1566`). One, initiative drafting at `:775`, fails open the same way (`llm_source = None`) and needs the same reading. `failure-mode-visibility`, `failure-is-not-a-result` |
| PB-132 | Synchronous database reads inside `async def` handlers hold the event loop | Open | 2026-12-12, declared by PB-130. `gaps_router.analyze` (`:195`) and other `async def` routes call `get_session()` inline, while `get_progress` and `health` already use `asyncio.to_thread`. Each one holds the worker's loop for one DB read. PB-130's probe shows these were **not** the cause of its stall: the loop's maximum was 0.86s. But under swap, a direct Postgres read reached **7.1s**, and a read that slow inside an `async def` would stop every request on the worker. A sweep, not a one-line fix: grep `async def` routes for an inline `get_session()`. `grep-for-siblings` |

---

## P3 — Post-v1

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-040 | Live crawl of standards bodies (vs local PCF PDFs) | Open | Industry agent today syncs local `ReferenceDocs` |
| PB-041 | Additional vertical frameworks (BIAN, Microsoft CDM, …) | Open | Beyond APQC + eTOM/SID seed |
| PB-042 | Unsupervised autonomous agents (non draft-then-verify) | Open | Explicitly out of current scope |
| PB-043 | Multi-tenant hosted deployment + hardened auth | Open | Dev Keycloak only today. Per-engagement access within one deployment split out to PB-047 (P0) |

---

## PB-104 scope — OTS side (decisions final 2026-09-15)

**Owner decision 2026-09-17: AgentSmith work stops after G1.** G1 (rules registry, design-time pillars and deviations, terminal-only approvals, parsed sign-off, the gate running with Pydantic and spooled spans) is built and vendored here. G2–G7 are paused, so the OTS steps below keep only what the vendored gate can do, each with its declared gap. The paused framework mechanisms remain tracked **only** in AgentSmith: `FIXES_AND_CLEANUP.md` § "Governance enforcement (G1–G7)", design `.agent-rfc/designs/governance-enforcement.md`. OTS keeps only its own side. Tenant design: `.agent-rfc/designs/governance-enforcement-tenant.md`.

PO requirements:
- **R1:** design, review, gating and CI rules are followed without exception.
- **R2:** the knowledge graph is built from the start, and reviews use it.
- **R3:** at design start, in any IDE, the owner is asked for permission to deviate.
- **R4:** one artifact per type.
- **R5:** enforcement lives in the IDE and on the machine, with no GitHub-plan dependency.

PO decisions (2026-09-15):
- **Documents:**
  - **Design document:** one living `docs/DESIGN.md`, current state only.
  - **Review log:** one append-only `docs/REVIEW_LOG.md`.
  - **`SPECS.md`** merges into DESIGN.
  - **User manual:** is the operations manual.
  - **`OPERATIONS.md`** splits three ways: high-level view → README; Administrator/Operator procedures → UserManual; deployment architecture and runbooks → DESIGN.
  - **`DemoScript.md`:** git-ignored, for the launch video.
  - **`manual-test-script.md`:** kept, and must cover the whole platform.
  - **`review-levers-history.md`:** moves into AgentSmith's review log.
- **Enforcement:**
  - Layers: rule files + IDE hooks + git hooks + bypass sweep. The local file lock stays a future extension.
  - The sweep replaces the trailer stamp (D3).
  - Gate hooks run in the framework environment with Pydantic and OTel (option B, no deviation).
  - Approvals are recorded by a terminal-only `agentsmith approve`.
  - The legacy records format stays for KYC Sentinel (D4).
  - OTS existing dataclasses and uninstrumented code are allowlisted, shrink-only, against PB-102 and PB-103 (T-D1).

| # | OTS item | Lands with |
|---|----------|------------|
| T1 | Vendor `templates/agent-rules.yaml` + `.agenticframework/governance.json`; move tenant-specific CLAUDE.md text into `extends`; regenerate every rule file with drift blocking; add `## Pillars / ## Deviations / ## Dependencies` to active designs | G1 |
| T2 | Hook configs for Cursor, Antigravity, VS Code Copilot, Gemini CLI and Codex: session-start context and the turn-end review check. Edit blocking stays Claude-only — per-IDE payload adapters were G2 | Partial, no G2 |
| T3 | Remove `continue-on-error` / `\|\| true` from the governance CI steps, once PB-050 and PB-101 close. The bypass sweep and `pre-commit`/`pre-push` were G3: a `--no-verify` commit is caught by CI after the push, not refused before it | CI bypasses absent. `test_governance_ci.py` fails if one returns. Local `kg check` and `rules check` exit 1. G3 remains. GitHub has not run this `main` |
| T4 | Commit the knowledge graph and fail CI when it is stale; scope reviews with it by hand. The impact query and the verified `KG query:` hash were G4 | Partial, no G4 |
| T5 | **Deferred (owner, 2026-09-17)** — single-artifact consolidation waits until one design file and one review log are enforceable, rather than adopted by convention while the gate enforces per-slice records | Deferred |
| T6 | `services/api/tests/test_repo_pillars.py`: no new dataclass models, async route handlers, every write entrypoint traced, no direct provider SDK call — each with a shrink-only allowlist against PB-102 / PB-103. Folds in the existing AST scan so there is one scanner | OTS tests, no G6 |
| T7 | `manual-test-script.md` rewritten for the full platform, with a check mapping all 16 `apps/web/app` routes to steps. `verify_system --governed` was G7 | Partial, no G7 |
| Future | Local file lock on gated paths until approval (option D); and the paused G2–G7 mechanisms, if AgentSmith work resumes | — |

## Historical order (2026-09-15)

Superseded for planning. The owner sets the order from the working-tree note above. Kept so the September reasoning is not lost.

1. **PB-050** — get CI green first; nothing after it has a trustworthy gate.
2. **PB-047 → PB-048 → PB-049** — one auth/scope design (who sees which engagement, where scope comes from, role mapping).
3. **PB-082 + PB-083 (design only)** — decide the template content model and the adapter / validation / triage architecture before building more UI on today's shapes; PB-086 and PB-087 follow from both.
4. **PB-051, PB-052, PB-072, PB-073** — flow bugs a consultant hits in the first workshop. Re-check PB-052 against the zero-sidebar shell first.
5. **PB-074 → PB-077** — fix the alignment input before building evals on top of it.
6. **PB-054 + PB-056 + PB-081** — two gates, per-stream attestations, and versioned approvals share one data model, and each step writes an audit event.
7. **PB-001** — SF/Jira creds (ops only when accounts exist).

Not in that list, and open since 2026-11-22: **PB-105** (wizard step 7), **PB-106** (config ladder), **PB-107** (template `tenant.id` raises).

---

## Review 2026-09-15 — solution architecture + business analysis

**Method:** Levers in [review-levers.md](./review-levers.md), applied to the docs set, every route under `apps/web/app`, the shell/navigation components, the core workspaces, the API auth/scope/approval paths, and CI. No code changed. Evidence was checked in code; **R-xx** ids are this review's finding ids, cited from the PB rows above.

**Gates at review time:**
- Web unit: 98/98 pass.
- API: 27 passed, 27 errored locally, because Postgres was not running.
- CI `main` run 34815952237: fails at *Lint (ruff)*, so the API tests never ran. `ruff check .` finds 69 errors, and `ruff format --check` would reformat 53 files. The *Security harness* job also fails.

**PO decisions taken during the review (2026-09-15):**
1. The approval rules stay as they are: consultants may approve, and any stakeholder may approve a stream. Fix the docs, not the code.
2. Per-engagement access control is a v1 blocker (P0).
3. Production CD is scaffolding for now.

### P0

- **R-01 → PB-047** · `consistent-auth-gates`, `declared-vs-enforced`
  - `engagements_router.list_engagements` returns every row with no actor filter, and `get_engagement` has no membership check. The same holds for every tenant router that takes an `engagement_id`.
  - `create_engagement` hard-codes participant "Alex Morgan" whoever the actor is (`engagements_router.py` ~L294).
  - SPECS §2.2 promises "engagement-scoped rows". The scoping is only a naming convention; nothing enforces it.
  - A stakeholder at client A can open client B's engagement, and its audit trail and PDF.
- **R-02 → PB-048** · `untrusted-headers-are-not-a-session`, `channel-precedence`
  - `audit.get_actor` validates the Bearer token, then takes `function_units` from the browser-set `X-OTS-Function-Units` header. A signed-in stakeholder can widen their own scope.
  - In the web app, `RoleProvider` defaults scope to `["finance","operations"]`, and `setFunctionUnits` is never called by any UI. No real stakeholder can get any other scope.
  - The Review hint "Switch stakeholder scope to …" and UserManual §2/§8.3 ("Role radio sets role + function units") point to a control that doesn't exist.
  - Decide where scope lives: an IdP claim or group, or a participant record (PB-047).
- **R-03 → PB-049** · `guards-must-be-able-to-fail`
  - `auth.claims_to_identity` returns `consultant` for any token without the `stakeholder` realm role. Any realm user, including an unrelated client app's user, gets full consultant rights.
  - `verify_aud=False`, so tokens minted for other clients in the realm are accepted.
- **R-04 → PB-050** · `run-the-gates-ci-lists`, `environment-parity`, `gate-integrity`
  - The API tests hard-code `postgresql://ots:ots@localhost:5434/postgres` (`test_get_write_auth.py`, `test_engagement_config.py`). CI provides `postgres:16-alpine` on 5432 as `test:test`, and SPECS says Postgres 17.
  - Once ruff passes, 27 of the 54 API tests will error in CI.
  - There is no web unit job (known; noted in Repo gates).
  - Every push since onboarding (2026-09-12) is red, so the process gates currently certify nothing.

### P1 — business flow and UI

- **R-05 → PB-051** · `failure-is-not-a-result`, `no-fake-offline-fallback`
  - `OntologyWorkspace` loads its task list through `processService.listTasks`, which reads `lib/mock/process-store`'s in-memory cache.
  - On a fresh page load (a deep link, the stepper, or sidebar Ontology before Process was opened in this tab), `ensureProcessState` seeds the **fixture** baseline (`Task_credit`, …).
  - The BPMN-link panel then offers tasks that aren't in the engagement's stored BPMN. Links and alignment evidence can point at ids that don't exist.
  - 2026-11-25: a BPMN link is refused when the id is not in the stored process, or in the baseline file when nothing is stored. A stored link that is not in the process is named on the panel. The local process seed is empty, not the fixture catalog. A fresh demo comment uses `Task_9_2_1_3`. Existing databases are not rewritten. PB-051 is archived.
- **R-06 → PB-052** · `intuitive-journey`, `no-copy-paste`, `test-the-contract`
  - The Process and Ontology pages pass `firstLoadedStream(engagement)` to the shell, so stepper and sidebar links always target the first loaded stream, not the one on screen.
  - Breadcrumbs disagree: Ontology's stream crumb goes to `/process`, while Process's stream crumb goes to the stream detail page.
  - `ENGAGEMENT_NAV` re-implements `workflowStepHref` inline. `nav-truth.test.ts` only checks that the sidebar source contains the token `loadedStream`.
- **R-07 → PB-053** · `intuitive-journey`, `keyboard-and-screen-reader-operable`
  - `SidebarNavItem` uses prefix matching, so "Overview" (`/engagements/{id}`) carries `aria-current="page"` on every engagement page, and "Value streams" is active on every stream page.
  - With no stream loaded, Streams, Process and Ontology are all active at once.
  - `currentStep` is mislabelled:
    - Dashboard: `streams`
    - Reality: `teleology`
    - Audit: `review`
    - Connectors: `connectors`, which isn't in `WORKFLOW_STEPS`, so no step lights up
    - Alignment and Initiatives: no stepper at all
- **R-08 → PB-054** · `intuitive-journey`, `docs-match-behaviour`
  - SPECS §6.1 orders the journey Teleology → Reality → Alignment → Initiatives → Workshop → Review.
  - The sidebar "Journey" goes Teleology → Review and files Reality, Alignment, Initiatives and Workshop under "More". The 1–5 stepper omits them.
  - The dashboard "Consultant toolkit" omits Reality, although UserManual §3.3 lists it, and the toolkit is hidden until a baseline loads.
  - "Submit stream for review" exists only at the bottom of **Review** ("Ready to submit"), not on Streams or Process where the work is done.
- **R-09 → PB-055** · `declared-vs-enforced`, `single-source-of-truth`
  - `valueStreams[].enabled` is only read by the config panel and dashboard. The streams grid, the process and ontology routes, `firstLoadedStream`, workshop, review, alignment and `/progress` all ignore it.
  - UserManual says turning a stream off "hides it from workshop"; it doesn't.
  - A custom stream `label` shows only on the dashboard.
  - The Streams page hard-codes `{n}/5 loaded`, and the engagement card falls back to `|| 5`.
  - 2026-11-25: a disabled stream is not the first loaded stream, and workshop, review, connectors, and the alignment report omit it. Progress process and teleology evidence uses enabled streams only. The card prints loaded/in-scope, and an empty scope is `0/0`. Review uses the saved label. A direct URL to a disabled stream still opens that page. PB-055 is archived. PB-060 stays open.
- **R-10 → PB-056** · `validate-on-the-receiving-side`, `out-of-order-and-repeated`
  - `teleology_router.update_row` edits rows in any status, and process/BPMN/ontology writes never touch stream approval. A sign-off can describe content that has since changed.
  - `ApprovalRequest.approval_status` is a bare `str` (`engagements_router.py` ~L100): any value and any transition is accepted, e.g. `draft → approved`, or an arbitrary string.
  - Decide the policy: lock after approval, reset to draft on edit, or snapshot what was approved.
- **R-11 → PB-057** · `failure-is-not-a-result`, `intuitive-journey`
  - Stream cards show "Processes 12/15/18…" and "OWL classes 28/33/…". These are computed from list position (`value-streams.ts` L55–56), not from the baseline.
  - `processService` mirrors every load into `lib/mock/process-store`, and `tasksForState` falls back to fixture tasks.
  - Connectors ship a **"simulate error"** toggle and a pre-filled `https://acme.my.salesforce.com` instance URL.
  - 2026-11-25: the catalog no longer carries position-based process or class counts. Task lists come from stored BPMN; a missing process is an empty list. The connector URL starts empty, and preview has no simulate-error branch. The stream-card screen that showed 12/28 is gone. PB-057 is archived.
- **R-12 → PB-058** · `denied-vs-missing`
  - `apiFetch` throws on 404 and 403, so every page's `if (!engagement) notFound()` is unreachable. An unknown id shows "Could not load engagement" with **Retry**.
  - The stream detail page calls `notFound()` ("does not exist") for a stream that exists but isn't loaded, while the Process page doesn't gate on it.
  - 2026-11-25: a 404 calls `notFound()` and links back to engagements. It is not "Try again when the service is up". A 403 says "You cannot see this". A 401 stays sign-in. Any other failure keeps the retry. The membership gate still uses one 404 for a missing engagement and a non-participant, so that 404 is not labelled denied. A stream on the engagement with no baseline says "Baseline not loaded". PB-058 is archived.
- **R-13 → PB-059** · `declared-vs-enforced`, `ambiguous-signals`
  - `create_engagement` always writes `status="draft"`. No endpoint or UI changes it (only the seed sets `active`), yet the list and dashboard both show the status as a badge.
  - The "Participants" card counts the hard-coded consultant.
- **R-14 → PB-060** · `aggregates-name-their-scope`
  - `/progress` marks the steps complete on thin evidence:
    - `process`: any single tagged element in any stream
    - `teleology`: any non-empty row
    - `ontology`: any mapped class in any stream
  - It also ignores `enabled`. One tag on O2C checks "Process" for a five-stream engagement.
  - 2026-11-25: enabled streams were already the progress set (PB-055). A Current Flow, Data Model, or Target State check now requires every enabled loaded stream, and the stepper says "complete for every loaded stream in scope". No loaded streams is not complete. PB-060 is archived.

### P2 — quality and platform

- **R-15 → PB-061** · `irreversible-needs-confirmation`, `no-double-submit`
  - Reject (in Review and Teleology), Dismiss (initiative or solution option), Demote seed and Apply BPMN edit all fire on click. Only engagement delete and the config panel confirm.
  - Reject records no reason, so the consultant gets no feedback to act on.
  - "Draft initiatives with AI" stays enabled with fewer than 2 loaded streams and returns 409; UserManual §12.4 documents that symptom instead of preventing it.
- **R-16 → PB-062** · `ambiguous-signals`
  - `review-service` lists consultant-accepted solution options and initiatives as `approved`, and counts them in the "Approved" summary, alongside real stakeholder approvals.
  - Resubmit for teleology only shows text, with no link.
  - Status messages have no `aria-live`.
  - Every action rebuilds the queue from 5 endpoints.
  - 2026-11-25: a consultant-accepted option or initiative uses status `accepted`, the badge says "Consultant accepted", and that count is not added to Approved. Stakeholder sign-off stays `approved`. The resubmit link, `aria-live`, and the five-endpoint rebuild were not this slice. PB-062 is archived.
- **R-17 → PB-063** · `keyboard-and-screen-reader-operable`
  - `WorkshopWorkspace` listens for keys on `window` and only ignores `INPUT` and `TEXTAREA`.
  - Pressing Space on a focused button, select, combobox or contenteditable advances the slide, and `preventDefault` swallows the button's own activation.
  - 2026-11-25: the handler asks `workshopKeyIntent` first. A native control (`BUTTON`, `INPUT`, `TEXTAREA`, `SELECT`, `OPTION`), a contenteditable region, an ARIA widget role that owns Space or an arrow, or any node inside one keeps the key, and `preventDefault` only runs when the slides act. The listener stays on `window` so Space still advances from `body`, and a link is left navigable because Space does not activate one. PB-063 is archived.
- **R-18 → PB-064** · `when-the-fallback-fails`, `failure-mode-visibility`
  - `delete_engagement` clears Fuseki graphs only for the 5 `STREAM_TYPES`. It never clears `urn:ots:engagement:{id}:seeds`, and `except Exception: pass` hides failures.
  - `AgentScheduleRow` has no `ondelete` in `db_models`; only the migration adds CASCADE. That is a parity risk for `create_all` databases.
  - 2026-11-25: delete clears the seeds graph and every stream type the engagement's config and stream rows name, so a custom stream goes too, and then clears whatever the store still holds under `urn:ots:engagement:{id}:` — which catches a graph whose stream row was already gone. The listing query interpolates nothing; the prefix match is a pure function, and the trailing colon keeps `eng-1` off `eng-10`'s graphs. A clear that fails keeps its warning log and is named in an `engagement.graphs_not_cleared` audit event, with `listed` recorded separately so "nothing failed" and "the store could not be read" stay apart; the endpoint still answers 204 because the engagement is committed as deleted before Fuseki is touched. Schedule rows are now deleted explicitly alongside the other twelve tables, and `AgentScheduleRow` declares `ondelete="CASCADE"`, so `create_all` emits the same constraint and index name as migration `e1a2b3c4d5f6` — verified by compiling the DDL; no new migration. Not fixed, recorded in the review: `graph_uri` still interpolates an engagement id into SPARQL elsewhere in `fuseki_client`. PB-064 is archived.
- **R-19 → PB-065** · `failure-mode-visibility`, `ambiguous-signals`
  - `main.lifespan` swallows both the `init_db` and the Fuseki errors.
  - `/health` returned `status: "ok"` without checking Postgres. 2026-11-25: that half is archived with PB-070. `/health` is HTTP 503 when Postgres is down or not measured. The swallow remains this row.
- **R-20 → PB-066** · `docs-match-behaviour`
  - SPECS:
    - §7 says tokens go to `sessionStorage`; they now live in httpOnly cookies (PB-037/038).
    - §1 lists "SHACL enforcement" as out of scope, then says PB-030 shipped it.
    - The header version and README status still read 2026-07-18.
  - UserManual:
    - §2 says consultants "Cannot approve own submissions" (PO: current behaviour intended, so fix the doc).
    - §2 and §8.3 describe a function-unit picker that doesn't exist.
    - §3.1's "Config" hides streams from workshop (it doesn't).
    - §3.3 lists a Reality card.
  - README:
    - The repo layout shows flat per-stream baselines (they are per industry now).
    - It describes `docker-compose.yml` as "Fuseki + API".
  - Other pointers:
    - The `ontology/page.tsx` comment still mentions a "client-side mock store".
    - `cd-production.yml` cites "OPERATIONS.md §4 (GCP deployment specifics)", but §4 is *Operate*.
- **R-21 → PB-067** · `backlog-discipline`
  - These shipped with no PB id and no archive entry:
    - U1–U9 UI productization
    - honest-load / stream-owner (2026-08-30)
    - honest-writes / picker (2026-08-31)
    - mutation-siblings (2026-09-01)
    - AgentSmith onboarding (2026-09-12)
  - CRITICAL_REVIEW_2026-08-16 leftovers are neither tracked nor closed: R5 (`StreamTabs` vs `StreamChipBar`), R8 (systems catalog / OpenAPI mirror) and R14 (a `FusekiClient()` per router).
- **R-22 → PB-068** · `no-redundant-artifacts`
  - `apps/web/package.json` has 5 `@radix-ui/*` dependencies that nothing imports (the UI uses `@base-ui`).
  - The stepper's `connectors` branch is dead.
  - `engagementService.get` is typed `| null` but never returns null.
  - `lib/mock/*` mixes test fixtures with production-path code (`process-service`, `workshop-workspace`, `connectors-workspace`).
- **R-23 → PB-069** · `test-the-contract`, `test-that-cannot-fail`
  - 10 of the 23 web test files `readFileSync` component source and regex-match it.
  - Nothing renders navigation or checks the resulting hrefs or active state, which is how R-06 and R-07 got past a green suite.
- **R-24 → PB-070** · `declared-vs-enforced`, `environment-parity`
  - `cd-production.yml` runs automatically when CI succeeds and "deploys" through `deploy-placeholder`.
  - CORS is limited to a localhost regex.
  - `OTS_AUTH_MODE` defaults to `off` (the demo consultant) when no issuer is set, with no guard against that outside dev.
  - Label the pipeline as scaffolding and refuse to start with auth `off` outside a dev profile.

### Live walkthrough 2026-09-15 (browser, local stack)

Walked the consultant flow on a new engagement, `eng-1b3bd9c5` ("BA review walkthrough 2026-09-15", generic industry): create → load O2C and P2P → Process → Ontology → Teleology → Reality → Alignment → Initiatives → Review → Connectors → Workshop → Audit, plus the Stakeholder role on Teleology. LLM keys were set, but OpenRouter failed and the Claude fallback had no credits, so every agent call returned 502.

**Confirmed in the UI:**
- **R-02:** the role menu has no function-unit scope control.
- **R-05:** Ontology "BPMN links" lists "Create requisition / Approve spend / Issue purchase order". None of these exist in the stored P2P BPMN, which has 95 APQC tasks such as `Task_4_1_1_1`.
- **R-06:** on the P2P process page, the stepper's Ontology and the sidebar's Process/Ontology all go to O2C. 2026-11-25: the sidebar is gone. The stream tabs follow the URL. The stepper and the footer still use the first loaded stream, so a P2P page opens O2C when O2C is loaded ahead of it. PB-052 stays open.
- **R-07:** four sidebar items are marked current at once on the Streams page. 2026-11-25: that sidebar is gone. The stepper marks one step. PB-053 is archived.
- **R-11:** stream cards show 12/28, 15/33… before loading. Connectors show "Simulate preview error" and acme instance URLs. 2026-11-25: PB-057 is archived. Those counts are not on the catalog. The connector form does not start on an Acme URL.
- **R-12:** an unknown engagement id shows "Could not load engagement… Try again when the service is up", with no shell and no way back. 2026-11-25: that id is not found, with a way back. PB-058 is archived.

**New findings:**
- **R-25 → PB-071** · `stale-data-is-labelled`, `intuitive-journey`
  - Loading baselines on Streams updates the cards only. The stepper keeps Process/Ontology/Teleology disabled and the sidebar Process link still points to `/streams`, until a full reload.
  - The shell gets `loadedStream` from the server render, and the stepper refetches only when `engagementId` or `currentStep` changes. 2026-11-25: the stepper also refetches on `ots:wizard-progress-changed`, and Step 1 save emits that event. PB-071 is archived. The page was not clicked.
- **R-26 → PB-072** · `failure-mode-visibility`, `when-the-fallback-fails`
  - `OntologyWorkspace.loadData` awaits `agentTriggerService.onOntologyGraphReady`, an LLM call, before clearing its loading state. The page stayed on "Loading ontology from Fuseki…" for over 2 minutes while the provider was slow (`llm.py` timeout is 120 s per provider).
  - When the call returns 502, `catch { return null }` drops it with no message.
  - The 60 s debounce lives in module memory, so every new tab or reload re-fires the LLM call.
  - The draft should run in the background, after the graph renders.
  - 2026-11-25: the graph and the process map are stored before the draft starts. A thrown draft is a warning on that page, not a failed load. A second ontology draft inside 60 seconds does not start, including after a reload when `localStorage` is available. PB-072 is archived.
- **R-27 → PB-073** · `ambiguous-signals`, `failure-is-not-a-result`
  - Reality on an untouched, freshly loaded O2C shows "Enterprise reality · 0", marks all 140 baseline steps REMOVED, and reports the diff as +0 / −140.
  - The process state is only created when someone opens Process for that stream. "Not yet customised" is reported as "removed", which is misleading in a stakeholder interview.
  - Likewise, the default Steps tab says "No steps yet" right after a baseline load.
  - 2026-11-25: an unstored process shows the baseline and `customised` false. It is not a removal list and not a measured zero diff. A native or copied empty actor-method list says the baseline is loaded and has not been seeded. PB-073 is archived.
- **R-28 → PB-074** · `ambiguous-signals`
  - Alignment for O2C scores **10/100** with no goals, no tags and no classes. All 10 points come from "Feedback resolved 10/10" when zero feedback exists.
  - Reality shows the same score, and "Steps with weak teleology link 0" while no teleology exists.
  - "Bridge gaps with AI" is enabled with 0 goals, so the LLM agents get an empty or misleading input.
  - 2026-11-25: no comments score 0 and the breakdown says "No feedback filed". Resolved comments still score 10. Bridge gaps returns 409 when the stream has no goals, and the button is disabled for the same fact. Reality says "No teleology yet" when none is recorded. PB-074 is archived. PB-077 stays open.
- **R-29 → PB-051 / PB-076** · `grep-for-siblings`, `out-of-order-and-repeated`
  - The default Salesforce field mappings target `Task_validate/credit/fulfil/invoice/collect`. None exist in `data/baselines/generic/o2c.bpmn` (whose ids look like `Task_3_4_1_1`), so Apply writes into nothing. This is a sibling of R-05.
  - 2026-11-25: a new mapping leaves the process step blank. A `bpmn_task` id that is not in the process is a conflict, including when the process has no steps, and Apply does not write it or call that a completed import. A matching label does not count. Rows already stored on an existing database are not rewritten; preview and apply still refuse them. PB-076 stays open.
  - The Connectors page shows "Couldn't load this workspace" on first visit:
    - The list and mappings GETs run concurrently, and both call `_ensure_state`, which inserts connection rows keyed on (engagement, type).
    - One request fails (browser status 0: the unhandled error response carries no CORS header).
    - A reload works.
  - 2026-11-25: the seed is idempotent. The request that loses the race rolls back, re-reads, and serves the rows the winner wrote, so the first visit no longer needs a reload. An `IntegrityError` with no rows behind it is still raised, so a real constraint failure is not reported as a seeded workspace. The engagement 404 still precedes the seed. Not fixed and not given a row: `process_router._ensure_state` (`services/api/process_router.py:89`) has the same read-then-insert shape for `(engagement, stream)`, with no page found that requests one stream twice at once. The missing CORS header on other unhandled 500s is also untouched. PB-076 is archived.
- **R-30 → PB-075** · `intuitive-journey`
  - Workshop mode builds **243 slides** for two generic streams, one per APQC level-4 step. The agenda and the Ask rail ("Who owns …?") walk every step, with no way to scope by sub-process, function unit, or "changed vs baseline".
  - A stakeholder session can't realistically use this.
  - 2026-11-25: the workshop opens on a session plan. Slides, Ask, and step capture include a step only when it matches the chosen sub-processes, function units, attendees, or changed steps. An empty plan is not the full catalog. A stream with no matching step is named and left out. The plan is for the visit and is not stored. PB-075 and PB-085 are archived.
- **R-31 → PB-078** · `intuitive-journey`, `fixture-truth`
  - The engagement list holds 61 rows with no search, filter, sort or archive; most are E2E leftovers ("Demo Globex parallel …", "E2E Telecom …").
  - Because of that data, the README demo seed `eng-acme-001` doesn't exist locally (the seed only runs on an empty DB). This belongs in the PB-066 docs item.
- **R-32 → PB-079** · `intuitive-journey`, `failure-mode-visibility`
  - User-facing jargon:
    - "Loading ontology from Fuseki…"
    - "Industry template from disk"
    - `urn:ots:engagement:…` in the Ontology toolbar
    - the raw `generic` slug in the industry picker
    - raw `baselineId: … · streamType: …` in audit details
  - Audit recorded create and baseline-load events, but neither the two failed `draft-ontology-links` runs nor the Fuseki graph initialisation.
- **R-33 → PB-077** · `gate-integrity`, `test-that-cannot-fail`
  - `eval-scorecard.yml` and `eval-hallucination.yml` run `scripts/run-evals.py` against `.agent-rfc/fixtures/golden_evals.json`, which holds 3 generic AgentSmith coding cases ("validate an email address", …). Green evals say nothing about OTS.

**Also observed (content, for the BA):** the generic P2P baseline opens with "Define manufacturing goals / labor and materials policies / outsourcing policies" (APQC 4.1 supply-chain planning) rather than requisition-to-payment. The Streams page also claims "function unit tags on every step", but the loaded P2P process has 0 tagged elements. Curate the baseline or correct the copy.

### PO decisions — round 2 (2026-09-15)

1. **Edits after approval → PB-056.** Approving snapshots what was approved; later edits start a new draft version. Design points to settle:
   - A "stream bundle" spans Postgres (BPMN XML, element meta, Actor–Method steps) and Fuseki (the stream graph). The snapshot must capture both together, e.g. a TTL export stored with the version.
   - Cross-references are versioned too. Goal links (`ots:supportsGoal`) point at teleology rows, and initiatives are drafted from alignment. Record the versions each artefact was built from.
   - Define which version each reader sees. Suggested:
     - Workshop, editing, Reality: the working draft.
     - PDF export, Review "approved" view, Gate-2 inputs: the last approved version.
   - Automated writers must not fork an approved version silently. That covers scheduled agents (`run-due`), connector Apply and AI Accept: they should either create a draft or be refused.
   - A rejected version is not approved, so edits continue on it; no new version is needed.
   - Comments anchor to element ids plus a version.
   - Review shows a diff against the last approved version, so the approver signs off on the change.
2. **Two review gates → PB-054.**
   - **Gate 1, current state:** process, ontology **and teleology**. Alignment measures current state against teleology, so approving only one side leaves Gate 2 reasoning over unapproved goals.
   - **Gate 2, recommendations:** solution options and initiatives.
   - Design points:
     - Gate 2 can be drafted at any time, but can only be approved once the Gate-1 versions it cites are approved.
     - A new Gate-1 version marks dependent Gate-2 items "based on superseded version".
     - Workshop mode is a presentation mode usable in either phase, not a step.
     - A cross-stream initiative has no single function unit, so **who approves Gate 2 is open** (see questions).
   - This also resolves PB-062: consultant-accepted AI output becomes a Gate-2 submission, not "approved".
3. **Rejection reason mandatory → PB-061.**
   - Proposed form: a required **category** from a short, gate-specific list **plus** required free text (a minimum length, not just "no").
   - The rejection becomes a feedback comment the consultant must resolve before resubmitting.
   - The category list has one home: an API-owned catalog, per `one-catalog`.
4. **Engagement status = customer/department contract status, updated by the consultant → PB-059.**
   - Proposed states: `proposed` → `active` → `on_hold` ↔ `active` → `completed` | `cancelled`.
   - Every change is audit-logged.
   - Display it as "Contract status" so it can't be confused with artefact approval status.
5. **Evals scope → PB-077.** Only the LLM agents that find gaps between teleology and the current state and recommend AI initiatives get evals: `bridge-gaps` (solution options) and `draft-initiatives`.
   - The alignment scoring they consume is deterministic, so it belongs in unit tests rather than evals. PB-074 must be fixed first, or the evals grade against a wrong input.
   - Proposed checks, on a fixed golden engagement:
     - Grounding: every option or initiative cites an existing gap, goal, function unit and stream.
     - No invented systems or streams.
     - Cross-stream initiatives only span loaded streams.
     - Schema validity.
     - Behaviour when the LLM is unavailable: an error, never an empty "success".

### PO decisions — round 3 (2026-09-15)

1. **Scope source → PB-047 / PB-048.** Decided:
   - The IdP (Keycloak) proves identity and coarse role (consultant or stakeholder) only.
   - Function-unit scope and engagement membership live in a per-engagement participant record, maintained by the consultant.
   - The `X-OTS-Function-Units` header stops being an input.
2. **Versioned approvals → PB-056.** Accepted as written in round 2.
3. **Cross-stream initiative approval → PB-054.** *Superseded by round 4, item 1* (parallel multi-approver plus forced approval was dropped as too heavy for a consultant-run tool).
4. **Rejection reason → PB-061.** Confirmed: required category plus required free text, using the gate-specific lists:
   - Gate 1: inaccurate current state, wrong function unit/system tag, out of scope, terminology mismatch, objective missing or wrong, needs more detail, other.
   - Gate 2: not aligned to objectives, effort/cost not credible, impact not credible, risk/compliance concern, duplicates another item, not feasible with current systems, other.
5. **Contract status → PB-059.**
   - States: `draft` → `active` ⇄ `on_hold` → `completed` | `cancelled`.
   - `completed` and `cancelled` make the engagement read-only.
   - The consultant may set **Re-draft**, which re-opens editing.
   - Each contract record captures start date, end date and contract reference.
   - A restart from draft opens a **new contract record** under the same engagement. The previous record stays as history, with its dates, reference and final status.
   - Artefacts carry over; edits to anything approved start new versions (PB-056).
   - Every status change and every new contract record is audit-logged.
6. **Model routing for evals → PB-077.** Decided: re-use AgentSmith's `runtime/models.yaml` (catalog + profiles). Design points:
   - **One routing path.** `services/api/llm.py` hard-codes OpenRouter `openrouter/auto` → Anthropic `claude-opus-4-8`, while evals would route through `models.yaml`. Give the two evaluated agents an OTS role in `models.yaml` (e.g. `ots_drafter`), bound per profile, and route `bridge-gaps` and `draft-initiatives` through it. Evals then grade the model production actually runs (`environment-parity`).
   - **Judge ≠ model under test.** In the `hybrid` profile the judge is `openrouter-gemini-pro` (`fail_below` golden 0.80); keep the drafter on a different model family so it isn't grading itself.
   - **Default profile is `local`** (small Ollama models; the judge is `falcon3:3b`), and CI has no Ollama. Run OTS evals with `AGENT_MODEL_PROFILE=hybrid` and an `OPENROUTER_API_KEY` secret.
   - **Unreachable judge ≠ pass.** The `models.yaml` header itself records that a judge 404 makes `run-evals` report NO VERDICT and exit 0. That is the same "green without grading" trap as R-33. The OTS eval job must fail on no verdict.
   - **Vendored copy and tenant edits.** *Superseded by round 4, item 3.*
   - **Keys.** The Anthropic key in `.env` had no credits on 2026-09-15, and OpenRouter calls also failed. Both need a working key before any eval can grade.

### PO decisions — round 4 (2026-09-15)

1. **Approvals are consultant-led → PB-054, PB-062.** OTS is predominantly a consultant's tool for running workshops and finalising the ontology (OWL), knowledge graphs, process BPMNs and gap-bridging initiatives. Approval stays light:
   - **The consultant self-approves** each gate (Gate 1 current state, Gate 2 initiatives), including cross-stream initiatives.
   - **An approval attestation is required per stream** the item covers: who approved for that stream (name and role or title), the date given, and remarks. Pick the name from the engagement's participant record (PB-047) or enter free text for someone outside OTS.
   - An item can't be marked approved until every stream it spans has an attestation.
   - No multi-approver workflow, forced approval, evidence upload, or notifications.
   - **In-app stakeholder approval stays available but optional.** A stakeholder with scope may still approve directly, which counts as that stream's attestation.
   - **Records:**
     - Attestations are part of the approved snapshot (PB-056).
     - They appear in Review and the PDF export.
     - Every attestation is audit-logged with the consultant as actor and the named approver in the detail (PB-081).
   - *Trade-off accepted:* an attestation is the consultant's statement, not a verified sign-off. The audit trail makes the consultant accountable for it.
2. **Administrator (super-user) role → PB-080.**
   - A platform-level administrator can update anything, including engagements that `completed` / `cancelled` would otherwise make read-only, participant records, contract records and approvals.
   - Every administrator action is audit-logged (PB-081).
   - The role comes from the IdP (a third coarse role next to consultant and stakeholder). PB-049's role mapping must never default anyone to administrator.
3. **Model routing → PB-077.**
   - **All** LLM-calling agents route through `models.yaml`: gap analysis, draft teleology, draft process tags, draft ontology links, draft BPMN edits, bridge gaps, draft initiatives, and the industry agent's `--llm-refine`. `llm.py`'s hard-coded OpenRouter → Claude chain is retired.
   - Eval scope stays `bridge-gaps` and `draft-initiatives`.
   - The tenant **owns and may edit** its `models.yaml`.
   - *Comment for AgentSmith (upstream, not this repo):* the vendoring/onboarding step should copy `runtime/models.yaml` into the tenant along with `scripts/` and `runtime/`. A later re-sync must not overwrite tenant edits to it. Either merge new catalog entries and leave the tenant's `profiles` alone, or report the diff for the tenant to apply. Today the vendored OTS copy already differs from `~/.agent-framework/runtime/models.yaml`, so this rule is needed before the next sync.
4. **Contract restart → PB-059.** Confirmed: "new record" is a new **contract record** under the same engagement. History is kept and artefacts carry over.

### Open questions for the PO / BA

*(none open as of round 4 — see the design review below for new ones)*

---

## Design review 2026-09-15 — stakeholder journey + enterprise validation

**Purpose tested:** a consultant presents template processes, ontology, knowledge graph and teleology (industry or generic) to an enterprise's stakeholders, and the stakeholders correct each one until it is realistic for their enterprise. Enterprise systems (Salesforce, ServiceNow, SAP, …) then validate and/or enrich the result, through a validation layer (semantic matching + triage) kept separate from the integration/adapter layer.

**Method:**
- Design-thinking pass over personas, jobs-to-be-done, journey stages and mental models.
- Browser walk of the stakeholder-facing screens on `eng-1b3bd9c5` (Workshop step, ontology and teleology slides; Reality; Process; Ontology; Teleology; Connectors).
- Reading the baseline artefacts (`data/baselines/generic/p2p.{bpmn,ttl}`, `telecom/o2c.ttl`) and the connector code (`connector_clients.py`, `connectors_router.py`).

No code changed. **D-xx** are this review's finding ids.

### Who is in the room, and what they need

| Persona | Job to be done | How they think about it |
|---------|----------------|-------------------------|
| **Consultant** (facilitator, author) | Prepare a credible starting point, run the session, capture every correction, turn it into finished artefacts and initiatives | Artefacts, coverage, what is still unconfirmed |
| **Business stakeholder** (process owner, function head) | Recognise "how we work", say what is wrong or missing, agree goals | Flows with decisions and handoffs; roles; *their* terms for things; outcomes and numbers |
| **System owner / architect** (IT, CRM/ERP/ITSM owner) | Confirm which system does what and which data is authoritative | Systems, objects, fields, statuses, integrations |
| **Sponsor** | Trust that the result is real before funding initiatives | Evidence, confidence, what changed from the template |

**Journey the product has to carry:** Prepare (pick template + scope) → Present (overview, then zoom) → Capture (corrections, in context, attributed) → Reconcile (triage input into changes) → Validate/enrich (system evidence, triaged) → Confirm (gates, attestations, PB-054) → Hand over (export).

**What works today:**
- The Workshop's plain-language framing ("Where Order to Cash should go", "The language of Order to Cash").
- The Ask rail's Skip / Park pattern, and the parking lot.
- Function-unit colour coding.
- The three-pane Reality idea: template | enterprise | goals.

The findings below are about what stops the journey from closing.

### Findings

- **D-01 → PB-082 · The artefacts don't model what stakeholders are asked to correct (P0).** This is the root cause: the UI can't help stakeholders recognise their business when the templates don't depict one.
  - **Process.** `generic/p2p.bpmn` holds 95 tasks in one straight line (96 sequence flows, 0 gateways, 0 sub-processes, 0 events besides start/end).
    - It is laid out about 19,000 px wide, in 2 lanes named `procurement_scm` and `finance`.
    - It starts "Define manufacturing goals" (APQC 4.1) and ends in corporate-card cancellation (9.6.3).
    - APQC PCF is a *classification of activities*, not a flow. Drawn as BPMN it shows a sequence nobody follows, so stakeholders spend the session correcting the drawing instead of their process.
  - **Ontology / knowledge graph.** `p2p.ttl` has 115 `owl:Class` entries: the same 95 activities plus 20 parent groups, with one `owl:ObjectProperty` (`precedes`). Telecom eTOM is the same shape (25 activity classes).
    - There are no business entities (Supplier, Purchase Order, Invoice, Contract), no attributes, and no relationships between them.
    - The Workshop's "language" slide therefore lists verbs ("Accept and validate sales orders") as "concepts".
    - Stakeholders review an ontology by checking their **nouns**: what a "customer" or "order" is here, and which system masters it.
  - **Teleology.** Free-text lists (see D-11).
  - **Direction:**
    - Keep APQC/eTOM as a **capability map** (L1→L3) used for scoping and coverage.
    - Present **reference flows** for the chosen L3 processes, with decisions, handoffs and system touchpoints.
    - Ship **entity ontologies** (e.g. TM Forum SID for telecom; a small cross-industry core such as party / product / order / invoice / case / asset, aligned to schema.org, which is already in the thesaurus).
    - Link activities to the entities they create or change: that link *is* the knowledge graph stakeholders can reason about.
    - Source of realistic templates is an open question below.
- **D-02 → PB-085 · There is no "prepare" stage.** A consultant can't choose which sub-processes (L2/L3), function units or attendees a session covers.
  - Result: 243 slides for two streams (PB-075), and an Ask rail with 141 open questions.
  - Add a **session plan**: scope, agenda, attendees and their function units (from the participant record, PB-047). Workshop, Ask and capture all read from it.
  - 2026-11-25: that plan is the prepare screen. Attendee function units come from the participant record. An attendee with no unit does not open every step. PB-085 is archived with PB-075. The plan is not stored on the engagement.
- **D-03 → PB-089 · One vocabulary is used for two audiences.**
  - Stakeholder-facing screens use "Teleology", "Ontology (OWL)", "Reality ↔ Objectives", "MATCHES BASELINE", "Actor–Method", "baseline", "Industry template from disk", "Loading ontology from Fuseki…", and unlabelled drop-downs showing `unset` / `none`.
  - Keep the technical terms in consultant authoring views. Presenter and stakeholder views use business language, for example:
    - "How the work flows"
    - "Business terms & data"
    - "Goals & measures"
    - "Owner"
    - "System used"
    - "Same as template / changed / new"
- **D-04 → PB-088 · The presenter shows detail without context.**
  - A step slide shows one activity ("O2C · Step 1 of 140") with no preceding/following step, no parent sub-process, no lane and no diagram. People understand a step by its neighbours and handoffs.
  - The ontology and teleology slides are read-only summaries with nothing to capture.
  - Follow *overview first, zoom and filter, details on demand*:
    - capability map → flow diagram of the selected process → step detail, with the path always visible;
    - capture available on every slide, including concepts, relationships, goals and measures.
- **D-05 → PB-086 · Feedback is too thin to be actionable.**
  - Every capture path writes free text with `targetType: "bpmn_element"` (`comment-thread`, `workshop-workspace`, `reality-workspace`). Stakeholders cannot comment on a concept, a relationship, a goal, a measure, or the flow as a whole.
  - Nothing records *which* stakeholder said it (the author is whoever is signed in, i.e. the consultant).
  - Replace comments-as-feedback with a **Correction**:
    - **target:** any artefact element, or a gap between two elements;
    - **type:**
      - rename / use our term
      - not applicable here
      - missing step or concept
      - wrong order
      - split / merge
      - wrong owner
      - wrong system
      - done differently (with description)
      - goal or measure change
    - **said by:** a participant, or a free-text name;
    - **priority**, and an optional **proposed change**.
  - Free-text notes stay, as one type among the others.
- **D-06 → PB-086 · No reconciliation loop.** "Resolve" in Review just closes a comment. Nothing shows which change it produced, or why it was declined.
  - Add a **triage → decision → change** loop: each correction is accepted (becomes a draft change, PB-056), declined (with reason, PB-061) or merged.
  - Add a "What changed and why" view for the sponsor and the export.
  - Human input and system findings (D-15) should share this loop.
- **D-07 → PB-087 · Nobody can see what is still template versus confirmed.**
  - Reality tries (and misreports: R-27), but the Process, Ontology and Workshop views show no per-element status.
  - Give every element a visible provenance/status: template · confirmed by (who) · changed · added · not applicable · system-evidenced (which system) · AI-suggested (pending).
  - Add a coverage bar per process: "38 of 52 steps confirmed". This is how a consultant knows when a session is done.
- **D-08 → PB-094 · The stakeholder only takes part through the consultant's screen.**
  - Participation today means the in-room role switcher. The round-4 decision keeps approvals consultant-led; capture can still be wider.
  - An optional **review pack**: a scoped, simplified page per stakeholder (their function units, their steps and terms), for reading and proposing corrections before or after the session. It reduces live-session load and gives quieter stakeholders a voice.
- **D-09 → PB-091 · The Process screen defaults to the most technical view.**
  - The default Steps (Actor–Method) tab shows methods, typed parameters, globals and dataflow validation, and is empty after a baseline load (R-27).
  - The BPMN tab is blocked on AI gap analysis (PB-072). The diagram is a 19,000 px single line, with lanes titled by slug.
  - Default to a readable outline or diagram; make Actor–Method an advanced view for consultants.
- **D-10 → PB-092 · The knowledge graph is unreadable at template scale.** The React Flow view of 115 nodes overlaps labels, and a large grey box covers part of the canvas.
  - Show the neighbourhood of a selected concept (focus + context).
  - Group by capability or entity type, with search, and an entity-relationship style once D-01 adds entities.
- **D-11 → PB-090 · Teleology can't hold what stakeholders commit to.** A row is `goals` / `gaps` / `ambitions` (string lists) plus four fixed org themes.
  - Stakeholders commit to **objectives with measures**: KPI, current value, target, horizon, owner.
  - Link each to the processes/steps and concepts that move it, visibly, on the same screen.
  - The Workshop teleology slide should capture these live; it is read-only today.
- **D-12 → PB-088 · The Ask rail interrogates instead of facilitating.**
  - It asks "Who owns X?" and "Which system runs X?" for each of 140 steps, which is survey fatigue.
  - It stays on step 1 while the ontology and teleology slides are shown.
  - It duplicates the step's own owner/system drop-downs.
  - Ask at sub-process level, allow batch answers ("all of these are Finance"), and keep gap-driven questions for what is actually unknown.
- **D-13 → PB-093 · Presenter visual design isn't made for shared screens.**
  - A dark, low-contrast editorial theme with small secondary text washes out on projectors and compressed screen-share.
  - Controls are unlabelled (`unset` / `none`), and the Next button sits under the Next.js dev badge.
  - Add a presenter theme: light/high-contrast, larger type, one focal element per slide.
- **D-14 → PB-072 · AI gates the primary views.**
  - Ontology waits for the link draft, and the Process BPMN tab waits for gap analysis (stuck >40 s on the walkthrough).
  - AI output should arrive *beside* the artefact as suggestions with a reason and provenance, never before it.
- **D-15 → PB-083 / PB-095 · Enterprise-system validation isn't separated into layers.**
  - **Today** `connectors_router.py` does all of it in one handler:
    - connection management;
    - adapter calls (`connector_clients.SAMPLERS`);
    - matching;
    - triage statuses;
    - applying results.
  - **Evidence is one value per field.** Salesforce: the latest non-empty value from `SELECT {field} FROM {obj} … LIMIT 5`; Jira: the latest of 10 issues. That shows a field exists, not how the process runs, its variants, volumes or entities.
  - **Matching is syntactic.** `target_field in task_ids or target_label.lower() in task_names`. No synonyms, SKOS thesaurus, embeddings or LLM.
  - **Mappings are conceptually misplaced.** A source field maps to a *BPMN task*. In reality, fields and objects map to **entities and attributes** (ontology), status values and transitions to **process steps and sequence**, and aggregates to **measures** (teleology). The seeded mappings also target fixture ids that don't exist (R-29).
  - **There is no triage.** Items are `ready` / `conflict` / `unmapped`, and Apply takes every `ready` item. Nothing can be accepted, rejected with a reason, deferred or merged per item.
  - **Apply writes raw values** into `element_meta.connectorData`, with no source record, timestamp or version, and never touches ontology or teleology.
  - **Coverage:** Salesforce and Jira only; no ServiceNow or SAP.
  - **Target architecture:**

```mermaid
flowchart LR
  subgraph A["Integration / adapter layer (per system)"]
    SF[Salesforce] --- SN[ServiceNow] --- SAP[SAP] --- JI[Jira]
  end
  A -->|"canonical Evidence v1<br/>(schema, status values & transitions,<br/>event logs, metrics, redacted samples)"| E[(Evidence store<br/>provenance + retention)]
  E --> V["Validation layer<br/>semantic matchers (labels, SKOS synonyms,<br/>embeddings, LLM via models.yaml),<br/>conformance checks, metric checks"]
  V -->|"Findings: confirms / contradicts /<br/>missing in template / missing in system /<br/>new candidate + confidence + explanation"| T["Triage ground<br/>accept · reject (reason) · defer · merge · bulk"]
  T -->|"accepted = draft change<br/>(same path as human edits, PB-056, audit PB-081)"| R[Process · Ontology · Knowledge graph · Teleology]
  R -. "artefacts to match against (read-only)" .-> V
```

  - **Adapter layer:**
    - Knows the external system only: auth, pagination, rate limits, schema discovery, PII redaction.
    - Emits a **versioned, system-neutral Evidence contract**: objects/fields/relationships; picklist and status values; status-transition or event-log rows (case, activity, timestamp); counts and cycle times; optional redacted samples.
    - Imports nothing from OTS artefact models. Adding ServiceNow or SAP (PB-095) means adding an adapter only.
    - Adapters and the matcher ship independently, so the contract needs a version and a compatibility window (`two-owners-two-cadences`).
  - **Evidence store:**
    - Snapshots with provenance: system, instance, query/extract id, extracted_at, extracted_by.
    - A retention and PII policy.
    - Re-running validation doesn't re-call the system.
  - **Validation layer:**
    - Reads evidence plus artefacts, and never calls a system.
    - Pluggable matchers:
      - entity/attribute ↔ ontology class/property (labels, SKOS thesaurus, embeddings, LLM judge routed through `models.yaml`);
      - status transitions and event logs ↔ process steps and order (conformance: missing, extra, reordered steps);
      - metrics ↔ teleology measures.
    - Emits **Findings**: type, confidence, explanation, links to evidence and artefact.
    - Deterministic rules run first; semantic matching adds candidates with confidence.
  - **Triage ground:**
    - A queue grouped by artefact.
    - Filters by type, confidence, stream, function unit and system.
    - Template vs system evidence side by side.
    - Per-finding accept / reject (PB-061 reasons) / defer / merge, plus bulk accept above a confidence threshold.
    - An accepted finding becomes a draft change marked *system-evidenced* (D-07), through the same change path as human corrections (D-06), versioned (PB-056) and audited (PB-081).
    - Declined matches feed back into the matchers as learned non-synonyms.
- **D-16 → PB-084 · Connector writes trust the browser.**
  - `ApplyRequest` carries the full `PreviewResultModel` from the client, and `apply_preview` writes its `source_value`s. A crafted request can write any value to any task (`validate-on-the-receiving-side`).
  - `connect`, `disconnect`, `preview` and `apply_preview` take `ActorDep` with no consultant check (only `update_mapping` has one), although the UserManual says stakeholders can't run connectors (`consistent-auth-gates`).
  - Salesforce SOQL is built by string formatting from mapping `source_field` values that a PATCH can edit. Allowlist object and field names from schema discovery.
  - In the target architecture, triage decisions reference server-held findings by id, never a client-posted payload.
  - 2026-11-25: apply derives what it writes from the stored mappings for this engagement, connector and stream, plus its own sample, and recomputes each status. `ApplyRequest` carries the stream and nothing else, so a crafted item is not written. `connect`, `disconnect`, `preview` and `apply` all call `require_consultant`; the two GETs stay open to a participant. The "Run preview" button is role-gated, so no control offers what the API refuses. Salesforce object and field names are checked against a bare-identifier pattern before they reach SOQL; a name that fails is not queried and reads as unmapped. Jira needs none — its JQL is a constant. Accepted: apply now calls the system a second time, so a value that changed since the preview is written as it is now. Still open and left to PB-083 / PB-095: allowlisting from real schema discovery, and findings held server-side and referenced by id. PB-084 is archived. 2026-12-04: both of those closed by PB-083 slice 3 — the SOQL is built only from names schema discovery returned, and apply names a stored snapshot by id and writes from its rows. The second live call and the "value changed since the preview" consequence are gone with them.

### Open questions for the PO / BA (design)

1. **Realistic templates (PB-082).** Where should reference flows and entity ontologies come from? Options:
   - licensed reference models (e.g. SAP Signavio, TM Forum SID/ODA, ACORD, HL7 FHIR, ISA-95);
   - a curated OTS core authored by consultants;
   - process mining of a pilot client;
   - LLM-drafted from APQC, verified by consultants.
2. ~~Evidence scope~~ — **answered 2026-09-15:** schema + event logs (process checks) + KPIs (goals); system integration optional (PB-096).
3. ~~Personal data~~ — **answered:** redacted sample records are stored too (retention + redaction policy in the evidence store).
4. ~~Presentation setting~~ — **answered:** both in-room projector and remote screen-share (PB-093).
5. ~~Review pack~~ — **answered:** in v1 (PB-094).
1. *(Templates — answered with sources; evaluation and options follow in the next section.)*

---

## Template sources evaluation 2026-09-15 → PB-082

**Brief (PO):** evaluate APQC, Microsoft Fabric IQ ontology, OTTR (ottr.xyz, UiO SIRIUS), OntoCommons and the hsu-aut Industrial-Standard ODPs, alongside the models already named (SID, ISA-95, FHIR, ACORD, …). Build the templates **first** as components in the DB (nodes, edges/classes, attributes, functions). Discuss options before building.

### What each source actually gives us

| Source | What it is | Components it supplies | Licence | Fit for OTS |
|--------|-----------|------------------------|---------|-------------|
| **APQC PCF** (cross-industry + industry PCFs) | Hierarchical classification of activities, L1 category → L4/L5 activity, with definitions and PCF ids | **Capabilities / activities** (functions) and hierarchy edges. No flows, entities or KPIs | Royalty-free use, modify and redistribute *with the prescribed attribution*. Some industry PCFs were co-developed with IBM under **separate terms**, so each ingested industry PDF must be checked | **Capability map** for scoping and coverage (keep). Not a flow, and not an ontology |
| **Microsoft Fabric IQ ontology** (preview) | Product feature: entity types, properties (typed, identifiers), relationships (directional, cardinality, attributes), data bindings to OneLake, instance graph, NL query | **Entity / property / relationship metamodel**. Content is limited to the MIT-licensed [Ontology-Playground](https://github.com/microsoft/Ontology-Playground) samples: 6 tiny domains (retail, e-commerce, healthcare, banking, manufacturing, education) of 5–6 entities each, RDF/XML round-trip | Playground MIT. Fabric itself is a commercial service | **Metamodel reference + interoperability target.** Export OTS entity ontologies in the Fabric IQ-compatible RDF/XML shape. The samples work as seeds only, not as industry templates |
| **OTTR** ([ottr.xyz](https://ottr.xyz), [UiO SIRIUS](https://www.mn.uio.no/sirius/english/research/ontology-engineering/ottr/)) | Templating language: parameterised RDF/OWL patterns, instances, bulk instantiation from tables (tabOTTR) and queryable sources (bOTTR) | **The pattern layer itself.** The public library ([tpl.ottr.xyz](https://tpl.ottr.xyz)) has generic OWL/RDF/RDFS patterns plus asset-maintenance templates (ISO 14224, FMEA); no business-process or business-entity packs | Lutra reference tool LGPL (Java). [maplib](https://github.com/DataTreehouse/maplib) (Python bindings over Rust, Apache-2.0) expands stOTTR over DataFrames. **The library's templates carry no licence statement — confirm before redistributing** | **How templates are defined and instantiated.** Makes every "component" an instance of a named pattern, with round-trip to RDF |
| **OntoCommons** ([ontocommons.eu](https://ontocommons.eu/tools)) | EU H2020 CSA (materials and manufacturing data documentation): the OCES toolkit, IndustryPortal ontology repository, bridge-concept templates, OCEANS editor; top/mid/domain-level ontology architecture | **Alignment approach and a repository to source domain ontologies**, not ready-made business templates | Per artefact (not stated on the tools page) | **Governance/alignment reference**, and IndustryPortal as a source catalogue. Low direct content value for sales/finance/HR-style processes |
| **IOF** (Industrial Ontologies Foundry, [spec](https://spec.industrialontologies.org/iof/)) | BFO-based Core mid-level ontology plus domain ontologies (release 202603: ~999 classes, 158 properties across 7 domains), incl. supply chain and maintenance; formal *planned/business process* semantics | **Entities, relationships and process semantics** for manufacturing, supply chain and maintenance | **MIT** | **Mid-level alignment + manufacturing / supply-chain entity packs.** Heavy BFO formality, so present stakeholders a simplified view |
| **hsu-aut Industrial-Standard ODPs** | OWL design patterns per standard. Umbrella repo **archived Dec 2021**; each pattern now lives in its own repo: VDI 3682 (formalised process description, v4.0.1), ISO 22400-2 (manufacturing KPIs, v1.4.2), DIN EN 62264-2 (ISA-95 MOM), ISA 88, DIN 8580, VDI 2860, VDI 2206, DIN EN 61360, OPC UA, WADL | **VDI 3682:** process, process operator, technical resource, product/energy/information inputs/outputs, predecessor/successor, decomposition — a **function I/O pattern**. **ISO 22400-2:** KPI, formula, elements, units — a **measure pattern**. **62264-2:** equipment / material / personnel / operations entities | **MIT** | **Strong patterns:** VDI 3682 matches OTS's existing Actor–Method model (actor ≈ technical resource/operator, method params ≈ typed inputs/outputs). ISO 22400 is a ready KPI pattern for manufacturing. Content skews to automation and manufacturing |

**Gaps no listed source fills:**
- **Reference business-process flows** (decisions, handoffs, system touchpoints) for cross-industry processes such as O2C, P2P and H2R. APQC gives the hierarchy; VDI 3682 gives the I/O and predecessor pattern; neither gives the flow. The options are consultant-authored reference flows, or AI-drafted flows built on the VDI 3682 pattern and verified by consultants (licensed models such as Signavio remain possible).
- **Cross-industry business entity core** (Party/Customer, Supplier, Product, Order, Invoice, Payment, Contract, Case, Asset, Employee). This can be seeded from schema.org (already in the thesaurus), the Fabric IQ samples and IOF Core terms, then curated.
- **Non-manufacturing KPIs** (DSO, perfect-order rate, cost per invoice, first-contact resolution, time-to-hire). ISO 22400-2 covers manufacturing only, so a generic KPI pattern with an OTS-curated catalogue is needed; the APQC Open Standards Benchmarking measures could be a source (licence to check).

### Proposed layering (for discussion)

| Layer | Content | Candidate sources |
|-------|---------|-------------------|
| **Metamodel / patterns** | Node kinds (capability, activity/function, entity, property, role/actor, system, KPI, goal) and edge kinds (part-of, precedes/next, decision, input, output, performed-by, uses-system, measures, supports-goal, subtype-of, related-to with cardinality) | OTTR patterns authored by OTS on top of tpl.ottr.xyz OWL/RDFS templates; VDI 3682 for function I/O; Fabric IQ for entity/property/relationship; ISO 22400-2 for KPI |
| **Mid-level alignment** (optional, hidden from stakeholders) | Upper-level typing for interoperability | IOF Core (MIT) |
| **Cross-industry core pack** | APQC capability map, reference flows for the 5 value streams, business entity core, generic KPI catalogue, goal patterns | APQC + OTS-curated flows/entities/KPIs (schema.org / Fabric IQ samples as seeds) |
| **Industry packs** | Industry capability maps, entities, KPIs | APQC industry PCFs; manufacturing: IOF domains + DIN EN 62264-2 + ISO 22400-2; asset maintenance: OTTR ISO 14224; telecom: TM Forum eTOM/SID (membership); healthcare: FHIR; insurance: ACORD (membership) |

### Options to decide

1. **System of record for template components**
   - **A. Postgres component catalog** — tables for packs, patterns, nodes, attributes, edges, functions. RDF/OWL (Fuseki), BPMN and SKOS become **generated projections**.
     - Per-element versioning, provenance, corrections, attestation, triage and audit are all relational and consistent with PB-054/056/081/086/087.
     - Needs an "axioms" escape hatch for OWL constructs the tables don't model, and SHACL checks on the projection.
   - **B. RDF-native** — Fuseki named graphs / OTTR instances are the record; Postgres only indexes.
     - Standards-native reasoning and direct OWL import.
     - Per-element versioning, comments and provenance need RDF-star or reification, the app logic becomes hard, and today's two-store drift persists.
   - **C. Dual-write both** — not recommended (drift).
2. **Authoring / import format**
   - **A. OTTR-first.** Each component is an instance of an OTTR pattern, stored as `(pattern, arguments)` plus typed columns.
     - Sources import through tabOTTR/bOTTR-style mappings: APQC Excel → Capability/Activity instances; Fabric IQ RDF/XML → EntityType/Property/Relationship instances; VDI 3682 / ISO 22400 / IOF OWL → pattern instances.
     - Expansion to RDF via **maplib** (Python/Rust, Apache-2.0) keeps the uv/Python stack; Lutra would add a Java runtime.
   - **B. Per-source Python importers** straight into tables. Faster to start, but there's no uniform pattern layer and each source is ad hoc.
3. **Engagement instantiation**
   - **A. Clone with lineage.** Copy pack components into the engagement with `derived_from` + template version. Simple edits; diff by comparing to the source; template upgrades are an explicit "compare with newer pack" action.
   - **B. Overlay / delta.** The engagement stores only changes against a pinned pack version. Gives a native "template vs enterprise" view and easier upgrades, but every read must compose the effective model and merge conflicts arise on upgrade.
4. **First packs to build**
   - **A.** Cross-industry core first (capability map, 5 reference flows, entity core, generic KPIs, goals), then one industry pack.
   - **B.** Manufacturing first, where the MIT patterns (VDI 3682, ISO 22400-2, 62264-2, IOF) are richest, then cross-industry.
   - **C.** Re-platform the existing 13 industries' APQC capability maps into the new model first, adding entities/flows/KPIs pack by pack.

**PO decisions 2026-09-15:**
- 1-A: Postgres catalog, with the OWL-axiom escape hatch specified.
- 2-A: OTTR patterns.
- 3-A: clone with lineage.
- First pack: **re-use the existing capability maps and weave the MIT patterns into the same model.**

Approach note: [`superpowers/specs/2026-09-15-template-component-model-design.md`](./superpowers/specs/2026-09-15-template-component-model-design.md) — **accepted 2026-09-15**. Its open questions are resolved: curator = both; IOF in v1; linear chain dropped. *Original recommendation below, kept for the record:*

**Recommendation:** 1-A, 2-A (maplib), 3-A, 4-A.
- The Actor–Method tables (`actors`, `methods`, `method_params`, `process_steps`) become the function/activity part of the component model, extended with decisions (gateways) and links from each function to capabilities and entities.
- The current Fuseki stream graphs are rebuilt as projections.
- Build starts only after these choices are confirmed, with a design doc under `.agent-rfc/designs/` (process gates).

---

## Related

- [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) — done items  
- [OPERATIONS.md](./OPERATIONS.md) — how to run / maintain  
- [SPECS.md](./SPECS.md) — architecture  
- [UserManual.md](./UserManual.md) — usage  
