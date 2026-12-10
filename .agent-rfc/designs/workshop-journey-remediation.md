---
status: active
scope:
  - apps/web/components/shell/**
  - apps/web/components/alignment/**
  - apps/web/components/reality/**
  - apps/web/components/initiatives/**
  - apps/web/components/process/**
  - apps/web/components/process-model/**
  - apps/web/components/workshop/**
  - apps/web/components/teleology/**
  - apps/web/components/bpmn/**
  - apps/web/app/engagements/**
  - apps/web/lib/**
  - apps/web/e2e/**
  - apps/web/ci-baseline.json
  - services/api/process_router.py
  - services/api/process_model_router.py
  - services/api/tests/**
  - .github/workflows/**
---
# Workshop journey remediation

Source: `docs/UI_REVIEW_2026-12-04.md`, a review of whether a consultant can run
an Ontology & Teleology workshop live, in a room, against `main` at `99cc2d7`.
Execution plan: `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`.
Every `file:line` below was re-verified by opening the file — first by that plan,
then again on `f3ea3fa` after the evidence-store branch landed on 2026-12-05.
This design is the gate's record for slices **S4–S15** of that plan.

## Problem

Thirteen defects in the live-room journey, each verified in code. One finding the
review raised (F15, the presenter stealing Space) is **already closed** on `main`
by `b667baa` and is not this design's work; it is listed here only so the
numbering stays legible against the review.

**F1 · The presenter and the standards-comparison screen are unreachable.**
`apps/web/lib/constants/navigation.ts:32-96` — `WORKFLOW_STEPS` has no
`workshop` and no `reality` entry, and `workflowStepHref` (`:139-168`) has no
case for either. `apps/web/components/shell/app-header.tsx:49-113` holds
wordmark, Functions popover, Settings gear, role switcher, theme toggle and the
stepper — no presenter or compare entry. The only `href` to `/reality` in the
codebase is `apps/web/components/teleology/objectives-context-panel.tsx:47-52`,
in a component **no screen imports** (3 grep hits, all inside its own file). The
only link to `/workshop` is `apps/web/components/reality/reality-workspace.tsx:235`
— on the page that is itself unreachable. Two of the five journey steps are
URL-only.

**F2 (containment half) · A step edit flattens a BPMN diagram it cannot represent.**
`services/api/process_model_router.py:573,605,627,793` call
`_persist_generated_bpmn`, which regenerates the diagram through
`linear_bpmn.py:38-102` — lanes, start, tasks, end, and no gateways — while the
BPMN tab is a full `BpmnModeler`. Element ids change `Task_*` → `Step_step-*`, so
`element_meta` system and function tags and OWL BPMN links stop resolving. This
design covers the **guard** only: refuse the Steps-tab write when the stored BPMN
holds any non-task flow node, and say so on screen. The old→new id carry-across
is PB-111 and needs its own design.

**F6 (reversible half) · A dismissed initiative cannot be restored.**
`apps/web/components/initiatives/initiatives-workspace.tsx:285` →
`handleStatus(item, "dismissed")` (`:159-193`), while
`apps/web/components/initiatives/initiative-card.tsx:165` hides Accept/Dismiss on
non-draft rows even though `services/api/solutions_router.py:29` accepts the
transition back. A mis-click's recovery path is editing the database. Dismiss
also fires with no confirmation (**PB-061**). Manual initiative authoring — the
other half of F6 — is PB-110; `solutions_router.py` has no create or update
endpoint and the step-6 design is silent on it.

**F7 · The headline score is named for a verdict it does not compute.**
`apps/web/components/alignment/alignment-workspace.tsx:285-286` ("Lowest
alignment scores first…") and
`apps/web/components/reality/reality-workspace.tsx:264` ("Alignment score ")
label a number built from `goals_defined` and `process_evidence` — capture
completeness, not alignment. "Not documented" and "not aligned" read identically,
which in a room means a function is told its work is misaligned when the truth is
that nobody wrote it down yet.

**F8 · Two destructive controls with no confirmation and no undo.**
`apps/web/components/process/process-workspace.tsx:563-597` — an outline button
labelled "Refresh steps from diagram" goes straight to
`processModelService.seedFromProcess`;
`services/api/process_model_router.py:844-867` → `_seed_from_tasks` (`:720-739`)
deletes every `ProcessStepRow`, then every `MethodRow` those steps used, then
every `MethodParamRow` of those methods — the input/output variable bindings, the
data-flow capture, go with them. Same screen, same shape:
`apps/web/components/process-model/process-model-workspace.tsx:448-451`, a
per-step `Trash2` that calls `deleteStep` on click with no dialog.

**F9 · Every BPMN drag saves the whole diagram and remounts the editor.**
`apps/web/components/bpmn/bpmn-editor.tsx:99-101` — `commandStack.changed` →
`saveXML` → `onXmlChange(xml)`, which bpmn-js fires on every command: a move, a
rename, a connection. `apps/web/components/process/process-workspace.tsx:466-480`
— `handleXmlChange` sets `processState.bpmnXml`, then awaits
`processService.saveXml(...)`, then awaits `runGapAnalysis()`, with no debounce,
no coalescing and no in-flight guard. `:657` feeds that same state back as
`xml={processState.bpmnXml}`, and `xml` is in the editor's effect dependency list
(`bpmn-editor.tsx:112`) whose cleanup is `modeler.destroy()` (`:108-111`). In a
room, dragging a task tears the canvas down and re-imports it, twice in flight.

**F10 · The Sign-Off screen shows the standard library as if it were the client's
directory.** `apps/web/app/engagements/[id]/review/page.tsx:16-27` passes
`engagementId`, `loadedStream`, `currentStep` and `title` — neither
`enterpriseFunctions` nor `functionUnits`. It is the only engagement route that
omits them (`grep -c enterpriseFunctions` over siblings → `review:0`,
`alignment:2`, `initiatives:2`, `reality:1`, `settings:1`, `audit:1`,
`connectors:1`). `apps/web/components/shell/app-header.tsx:82-86` renders
`FunctionDirectoryPopover` with whatever it got, and
`apps/web/lib/constants/function-units.ts:137-151` → `:124-126` resolves
`resolveEnterpriseFunctions(undefined, undefined)` through
`functionUnitsFor(undefined)` to the full standard `FUNCTION_UNITS` library — then
prints its count as fact.

**F11 · The e2e suite proves a journey the UI no longer affords.**
`apps/web/e2e/lib/demo-recording-flow.ts` targets ten controls that do not exist
— among them text `"Loading ontology from Fuseki…"` (`:87`, now "Loading data
model…"), text `"Stream teleology"` (`:102`), placeholder `"Add goal…"`
(`:103-104`), `button "Save row"` (`:106`), `link "Workshop mode"` (`:167`, now
"Present this stream") — and reaches screens by `page.goto`, so it would stay
green while the journey broke. The plan's own re-verification found the blast
radius larger than the review reported: that helper is imported by **eight**
specs, and `runParallelConsultantDiscovery` carries the same dead
`"Stream teleology"` selector at `:297` with a bypassing `page.goto` at `:307`.

**F12 · Six wizard reviews signed Group 5 without exercising it.**
`.agent-rfc/reviews/wizard-step3-data-model-graph.md:7-13` records one pass whose
`intuitive-journey` evidence is a loaded-template stream, while the custom-process
empty state the design added
(`.agent-rfc/designs/wizard-step3-data-model-graph.md:46`) was never opened — and
has no working control. `:16-23` marks `Group 5 · Intuitive UI [x] checked`,
where `~/.agent-framework/docs/validation-checklist.md` Step 2.4 requires
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
`matches-the-existing-component-language` be *declared* unverifiable rather than
silently included: "an unchecked lever and a satisfied one must not read the same
way".

**F13 · Step 7 has three names.** `apps/web/lib/constants/navigation.ts:88-95`
labels it "Sign-Off & Handoff" with `continueLabel: "Finish"`;
`apps/web/app/engagements/[id]/review/page.tsx:21,26` titles the screen "Review
and approve" with breadcrumb "Review". PB-105 records the `handoff` route as open
and not built; the exports live in Settings
(`settings-governance-workspace.tsx:83`). The stepper promises a handoff pack the
screen does not deliver.

**F14 · Step 7 is clickable before anything is captured.**
`apps/web/components/shell/engagement-stepper.tsx:109-113` — `item.step ===
"handoff"` is unconditionally `enabled`, alongside `scope`, while steps 2–6 gate
on `scopeReady`. The cost is a wasted click rather than a wrong screen, since the
queue's own empty state is honest (`review-queue-table.tsx:71-74`).

**F15 · CLOSED, not this design's work.** The presenter's `keydown` handler took
Space from every focused control. `b667baa` (2026-12-05) replaced it with
`workshopKeyIntent` (`apps/web/lib/workshop/key-intent.ts`, 164 lines of unit
test) at `apps/web/components/workshop/workshop-workspace.tsx:192`. PB-063 is
archived. S13 implements F16 and F17 only.

**F16 · The presenter's rails crowd out the stage.**
`apps/web/components/workshop/workshop-workspace.tsx:684` (agenda, `w-56`
`lg:block`), `:794` (Ask rail, `w-80` **`xl:block`**) and `:811-819` (parking
lot, `w-80`, no breakpoint — it opens whenever toggled). Below 1280px the Ask
rail, the prompt engine that drives the facilitation, is hidden with **no
alternative entry point**, while the parking lot still opens at full width. The
reachability defect is the finding; PB-093 (projector-safe theme) is adjacent and
stays open.

**F17 · An unlabelled destructive icon button.**
`apps/web/components/process-model/process-model-workspace.tsx:827` — a
`size="icon"` ghost `Button` whose only content is an `X`, removing a method
parameter, with no `aria-label`. The sibling at `:879` carries
`aria-label="Remove global"`, so this is an omission rather than house style.

## Approach

Twelve slices, each its own commit with its own `Design:` and `Review:` trailers.
They are ordered so the enforcement work lands before the work it is meant to
verify. Full instructions, expected command output and a "done when" per slice
are in the plan named above; this section is the shape and the reasoning.

**Why one commit per slice, stated here because the gate taught it the hard way.**
A merge commit cannot satisfy this gate: one commit carries one `Design:` trailer
(`scripts/process_gate.py:417` — `trailer()` returns a single value), so a commit
spanning several designs is refused path by path. The evidence-store branch had to
be replayed with `git cherry-pick` for exactly this reason. No slice below may be
batched behind another.

- **S4 · Make `ci-python-fastapi.yml` loadable again.** The workflow calls
  `./.github/workflows/eval-ttft-live.yml` (`:190`), which does not exist, so
  GitHub rejects the file whole and ruff, `kg check`, the RFC gate and the API
  suite **have never run**. Everything downstream that claims CI coverage is
  claiming it against a workflow that cannot load. First because nothing else is
  verifiable in CI until it does.
- **S5 · A frontend CI job that fails rather than skips.** `docs/review-levers.md`
  § Repo gates records the frontend has no CI job at all ("no Node/npm setup
  in-repo"). `npx tsc --noEmit` is 45 errors over 21 files and `npm run lint` is
  543 errors with 8713 warnings, so a gate that demands zero is red on arrival
  and would be switched off within a day; the slice ships a committed ratchet
  (`apps/web/ci-baseline.json`) that fails when a count **rises**, and declares
  the residue as PB-113.
- **S6 · Make the presenter and the standards comparison reachable** (F1). Links
  Reality from step 5, whose design already owns `components/reality/**` and the
  `[id]/reality/**` route, and **deletes** the orphaned
  `objectives-context-panel.tsx`. Deliberately *not* the review's proposed fix:
  that would have re-rendered the panel on the step-2/3 sidebars, which the
  approved designs explicitly removed
  (`wizard-step2-current-flow.md:33,72,145`,
  `wizard-step3-data-model-graph.md:21,42,97` — "objectives belong to Step 4",
  cited as `no-redundant-artifacts`). The orphaning was intended; the missing
  entry point was not.
- **S7 · Pass the engagement's function directory to the review route** (F10).
  One prop pair, matching the six sibling routes.
- **S8 · Name the headline score what it measures** (F7). "Alignment score" →
  "Capture completeness" in three strings; "alignment" is kept for a human
  verdict.
- **S9 · Confirm and rename the two unguarded destructive controls** (F8). Reuses
  the confirm `Dialog` already in `enterprise-functions-directory.tsx:205-242`,
  and renames "Refresh steps from diagram" to say that it replaces.
- **S10 · Give a dismissed initiative a way back, and make Dismiss confirm**
  (F6 reversible half, PB-061). Keeps Accept/Dismiss visible on non-draft rows,
  since the API already accepts the transition.
- **S11 · Stop the Steps tab from flattening a diagram it cannot represent**
  (F2 containment half). A precondition on the write plus an on-screen reason,
  not a data migration.
- **S12 · Step 7: one name, and gated like its neighbours** (F13, F14).
- **S13 · Presenter: give keyboard users their keys back, and the stage its room**
  (F16, F17 — **F15 is already done**, see Problem). The Ask rail gets the parking
  lot's toggle treatment and the two become mutually exclusive below `2xl`.
- **S14 · Repair the e2e journey, and stop the six wizard reviews over-claiming**
  (F11, F12). Surgical: four of the eight importing specs use only the clean
  helpers. Re-signs all six wizard Group 5 lines with the three unverifiable
  levers declared rather than implied.
- **S15 · One BPMN command, one save — and a precondition on the write** (F9).
  The largest slice: debounce, coalesce, an in-flight guard, and a precondition so
  a stale save cannot overwrite a newer one. **The `updated_at` compatibility
  window, stated here because `two-owners-two-cadences` requires it:** the web
  app and the API ship independently, so `expectedUpdatedAt` on `SaveXmlRequest`
  is **optional**, and `ProcessStateModel` gains `updatedAt` so a client has a
  value to quote back. Three combinations therefore have to keep working, and
  `services/api/tests/test_process_xml_precondition.py` pins each: a new client
  against a new API sends the stamp and gets **409** on a stale write; an **old
  client** against a new API sends nothing and keeps last-write-wins, exactly as
  before (`test_no_precondition_still_saves`); a **new client** against an old
  API sends a field that Pydantic's default model config ignores, so the write
  proceeds — no worse than today, and never an error the consultant sees. The
  window stays open until a slice that owns both sides can make the field
  required; nothing in this plan closes it, and closing it is not a
  client-side change.

Out of scope, each with its own backlog row and needing its own design: F3 (no
create-class path — PB-106 area, tracked as the plan's S16 with its own record),
F4 (no app/platform inventory — PB-108), F5 (teleology tests only processes and
functions — PB-109, blocked on PB-108), F6's authoring half (PB-110), F2's id
carry-across (PB-111), decision rights (PB-112), the ratchet residue (PB-113), and
the framework-side invariants (PB-114).

## Pillars

Lifted from `docs/UI_REVIEW_2026-12-04.md` § 4 · Pillar sweep, which was written
to be lifted, and re-pointed from the review document to this change where the two
differ.

- P1 applies — the journey has six approved
  designs (`.agent-rfc/designs/wizard-step1-scope-directory.md` …
  `wizard-step6-initiatives.md`) and step 7 is tracked as PB-105. **This design is
  the record for S4–S15**; S16 and the deferred findings above are explicitly
  outside its scope and need their own designs — F3, F4, F5, F6-full and the
  decision-rights gap must not be built under this record. Gap inside the pillar,
  not of it: F3 is a control the step-3 design specified (`:46`) and the build
  omitted, so the design-to-code link is not being verified at sign-off (F12),
  which S14 fixes for the six wizard records.
- P2 applies — every slice reuses what
  exists: the confirm `Dialog` already in
  `enterprise-functions-directory.tsx:205-242` (S9, S10), the `StatusBanner` and
  `WizardFooter` shared by all seven steps, `buttonVariants`, and the parking
  lot's existing toggle shape (S13). S6 **removes** a file rather than adding one.
  **0 new packages, direct or transitive** — see `## Dependencies`.
  `agentsmith gate kg impact` returned an empty impact set (`kg:e3b0c44298fc`)
  **because nothing gated was staged at the time**, not because the graph is
  silent: it covers 406 `apps/web/**` nodes and answers once a gated file is
  staged. Re-run it per slice **after `git add`**, and commit
  `.agent-rfc/fixtures/knowledge_graph.json` in the same commit as the gated
  change (the carry-forward S2 established).
- P3 gap — PB-103 — the UI's write paths emit no
  spans. `services/api/process_router.py:155-182` (`save_xml`, called once per
  BPMN command per F9), `process_model_router.py:573-627` (step mutations) and
  `solutions_router.py:157-227` (accept/dismiss) record audit rows but no
  OpenTelemetry span, so none carries `agent.name`, `tenant.id` or
  `llm.model_name`. PB-103 already records that only the template model emits
  spans; this design adds the routers above as named sites and instruments none of
  them.
- P4 applies — both repo gates run green before this
  design starts: `cd apps/web && npm test` → 168/168, and the API suite → 397
  passed with Postgres and Fuseki up from `docker-compose.yml`. Each slice names
  the test that fails before and passes after; they are listed per slice in the
  plan, and the shape is: S6, S7, S8, S12 assert the rendered string or href by
  reading the component source as text; S9 and S10 assert a confirmation exists
  and that a second click cannot double-submit; S11 asserts the router refuses a
  non-task diagram; S14 asserts each e2e selector resolves; S15 asserts one save
  per command burst. Declared unverifiable by machine, per
  `~/.agent-framework/docs/validation-checklist.md` Step 2.4:
  `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
  `matches-the-existing-component-language` — each slice's review record must mark
  them `gap` with what was looked at by eye, never `[x] checked` by implication.
  That is the defect F12 names, so this design must not repeat it.
- P7 applies — the files read hold the line:
  `"use client"` is present on every interactive component opened
  (`scope-directory-workspace.tsx:1`, `bpmn-editor.tsx:1`,
  `role-switcher.tsx:1`, `workshop-workspace.tsx`), the API routers are `async`
  with blocking DB work pushed through `asyncio.to_thread`
  (`process_router.py:150-153,180-182`), and the models are Pydantic V2 with
  `Field(alias=…)` (`process_router.py:60`). No `any` in anything read. PB-102
  records the remaining non-V2 dataclasses outside this scope. **Obligation, not a
  claim:** `apps/web/AGENTS.md` requires the relevant guide under
  `apps/web/node_modules/next/dist/docs/` be read before writing code; the
  installed version is **next@16.2.9** and that directory exists (`01-app`,
  `02-pages`, `03-architecture`, `04-community`, `index.md`). No guide has been
  read yet — this slice writes no code. Each code slice reads the guide for what
  it touches and records which one in its review pass.
- P8 n/a — this design wires no new endpoint. The OTLP
  endpoint stays `http://localhost:6006/v1/traces` per `CLAUDE.md`, and
  instrumenting the routers named in P3 is PB-103.
- P9 n/a — no orchestration in scope. The AI
  drafting paths the UI triggers ("Draft with AI", "Bridge gaps with AI", "Draft
  initiatives with AI") are single synchronous request/response calls from a route
  handler, not durable workflows, so neither MemorySaver nor Temporal/Celery is
  involved.
- P10 gap — PB-103 — three UI buttons call an
  LLM (`alignment-workspace.tsx:268`, `initiatives-workspace.tsx:237`,
  `teleology-workspace.tsx:423-436`) and the calls go through
  `services/api/llm.py`, which PB-103 records as reaching OpenRouter/Anthropic
  directly rather than through `runtime/llm_gateway.py` and the tenant
  `models.yaml`. This design adds no new call site. Worth noting against F6:
  because the initiative portfolio is AI-only, routing and cost decisions for that
  one agent determine whether the engagement's money output can be produced at
  all.
- P11 applies — the UI reads two classes of untrusted
  content and treats both as data. Connector-imported values land in
  `element_meta.connectorData` as fields, never as instructions; this became true
  on `main` with `d0ee4fd` (PB-084), which replaced a path that trusted the
  browser — a crafted payload wrote `{'injected': 'pwned'}` into
  `element_meta["Task_1"]["connectorData"]` on `f31e451`. PB-083 records the
  missing provenance on that path. LLM draft output is rendered as text in cards
  and rows and requires an explicit human Accept before it changes any artefact
  (`solutions_router.py:157-211`) — S10 keeps that gate while making the
  transition reversible. Out of scope, worth a separate look: a
  consultant-uploaded BPMN XML is parsed with `ET.fromstring`
  (`services/api/linear_bpmn.py`, `bpmn_utils.py:49`) without entity hardening.
- P12 n/a — nothing in scope touches a credential.
  The auth surface read passes bearer tokens through
  `apps/web/app/api/auth/{token,refresh,logout}/route.ts` and reads mode from
  `NEXT_PUBLIC_OTS_AUTH_MODE` (`role-switcher.tsx:22`) by name. No key, token or
  password appears in any file opened, and none appears in this document.
- P13 applies — with a residue declared below as PB-114 — the review recorded
  this as a gap on two counts and **this design closes both**: S4 makes the
  Python workflow loadable at all and S5 adds the frontend CI job the levers doc
  says does not exist, so the frontend gate can fail rather than skip; S14 repairs
  the e2e suite that navigated by `page.goto` around the journey it claimed to
  prove, and re-signs the six wizard Group 5 lines that read as checked over
  levers nobody could check. Nothing here weakens a check, threshold, exemption or
  allowlist. S5's ratchet is the one declared split: it proves "no new type or lint
  error" and declares the 45 existing `tsc` errors and 543 lint errors as
  PB-113 rather than pretending to a clean build. Residue declared, not papered
  over: four of the five framework invariants the owner asked for (a ~50,000
  expression corpus, the 11×9 commit-shape matrix, `scripts/ci_tree.py`, the
  CHANGELOG-cites-a-test rule) **cannot be built in this repository** — `scripts/`
  is de-vendored (`git ls-files scripts/` → 0) and the gate itself is installed
  from `setup-agentsmith@v3.0.0`, so they are AgentSmith work, blocked by the
  owner decision of 2026-09-17 recorded at
  `.agent-rfc/designs/governance-enforcement-tenant.md:20` ("no further AgentSmith
  work. G2–G7 are paused") and tracked as **PB-114**.
- P14 applies — no fixture, golden or baseline
  is re-pinned by these slices. S5 **adds** one (`apps/web/ci-baseline.json`),
  whose projection is "the count of `tsc` and lint diagnostics at the commit it
  was written", and which may only ever be lowered — a slice that raises it is
  mis-scoped. Adjacent risk recorded for whoever does PB-111:
  `data/baselines/**` BPMN is the projection that `extract_baseline_task_units`
  (`bpmn_utils.py:40-45`) reads for lanes, while `element_meta` pins a *different*
  projection of the same process keyed by element id — regenerating one against
  the other's shape is exactly the silent measurement change this pillar warns
  about, and is the mechanism of F2.
- P15 applies — the app is mostly good here now
  (PB-057, PB-058, PB-073, PB-074 all landed, and
  `apps/web/lib/api/workspace-load.ts` splits auth / error / ok so screens can
  render three states). Two live instances remain and both are fixed here: the
  "Alignment score" that means both "not documented" and "not aligned" (F7 → S8),
  and the Functions popover count on the review screen that means both "this
  engagement's functions" and "the standard library, because nothing was passed"
  (F10 → S7). They stay separate slices because their fixes are in different
  files.
- P16 applies — with a residue declared below as PB-110 — the review recorded
  two rungs with no next rung, and both get one: S10 makes a dismissed initiative
  restorable from the UI, since `solutions_router.py:29` already accepts the
  transition (F6), and S9 puts a confirmation in front of "Refresh steps from
  diagram", whose `_seed_from_tasks` deletes before it writes
  (`process_model_router.py:720-739`), so the prior state is no longer destroyed
  by a mis-click (F8). What remains declared rather than built: neither slice
  **snapshots** the prior state, so recovery is "do not do it" rather than "undo
  it", and the full authoring-and-undo surface is **PB-110**. S15's in-flight
  guard is the third rung — when a save is already running, the next command
  coalesces rather than racing it.

## Deviations

none

## Dependencies

none — direct or transitive. No slice in S4–S15 adds a package; every change
reuses components and helpers already in the tree (P2). A slice that appears to
need one is mis-scoped: stop and say so rather than adding it under this record.
S5 adds a committed JSON baseline, not a dependency.

## Levers

- `design-before-code` — this record exists before any of S4–S15 is written; the
  gate refuses the gated paths without it.
- `small-verified-slices` — twelve commits, each independently landable and
  reviewable, because one merge commit cannot carry twelve designs.
- `intuitive-journey` — caught F1: two of the five journey steps reachable only by
  typing a URL.
- `implemented-not-invoked` — caught F1's sharpest edge: `ObjectivesContextPanel`
  is built, exported, and imported by nothing.
- `single-source-of-truth` — caught F10 (the review route resolving its own
  function list) and F2 (two projections of one process, keyed differently).
- `one-catalog` — the function directory must come from one place; S7 makes the
  review route read the same one its six siblings do.
- `irreversible-needs-confirmation` — caught F8: two controls that delete
  captured work on a single click.
- `no-double-submit` — caught F9: no in-flight guard between a BPMN command and
  the save it triggers.
- `ambiguous-signals` — caught F7 and F10: a number whose name means two
  different things to the room.
- `aggregates-name-their-scope` — the headline score names what it aggregates
  (S8), and the Functions count names whose functions it counted (S7).
- `one-verdict` — caught F7: pass the verdict, not the ingredients for the room
  to re-derive; "capture completeness" is the verdict the number actually
  computes.
- `failure-is-not-a-result` — caught F10's second half: a missing prop resolves
  to the standard library and the count is printed as fact.
- `keyboard-and-screen-reader-operable` — caught F17 (an unlabelled destructive
  icon) and, before it was closed, F15. Declared unverifiable by machine per
  validation-checklist Step 2.4.
- `works-at-real-viewport-sizes` — caught F16: the Ask rail vanishes below
  1280px, which is the projector. Declared unverifiable by machine.
- `matches-the-existing-component-language` — the new confirmations reuse the
  existing `Dialog`, not a new one. Declared unverifiable by machine.
- `gate-integrity` — caught F11, F12 and, in the plan's re-verification, the
  unloadable CI workflow: gates that cannot fail. S4, S5 and S14 answer it.
- `run-the-gates-ci-lists` — caught the frontend having no CI job while the
  levers doc listed local gates as definitive; S5 adds the job, S3 corrects the
  doc.
- `docs-match-behaviour` — caught F13: the stepper, the screen and the route
  disagree about what step 7 is called.
- `grep-for-siblings` — found F8's second instance on the same screen and F11's
  eighth importing spec; every slice re-runs it before claiming a fix is
  complete.
- `no-redundant-artifacts` — S6 deletes the orphaned panel rather than wiring it
  back, which is what the step-2 and step-3 designs decided.
- `test-the-contract` — S11 and S15 assert what the router refuses, not what the
  component renders.
- `out-of-order-and-repeated` — caught F9: two saves can arrive reversed, and
  the second overwrites the first; S15 adds the precondition.
- `provenance-and-precedence` — F9's write had no stamp to argue from: whoever
  saved last won, and nothing recorded which read the write was based on. S15
  makes the row's `updated_at` the thing a client quotes back, so precedence is
  decided by the server against a value the client can show.
- `two-owners-two-cadences` — the web app and the API ship independently, so the
  precondition field is optional and the compatibility window is stated in
  `## Approach` above and pinned by `test_no_precondition_still_saves`.
- `early-exit-keeps-the-record` — found while writing S15: `save_xml` assigned
  the XML and then called `record_audit` with nothing between them, so a
  rejection added anywhere after the assignment would have audited a save that
  never happened. The 409 is raised **before** the assignment, and
  `test_a_refused_write_records_no_audit_row` pins it.
- `when-the-fallback-fails` — S15's rollback can itself race a new command. The
  coalescer answers it explicitly: a failed write asks for the last
  server-acknowledged XML, but reports `keep` instead when a newer command is
  already queued, so the fallback never discards work the consultant can see.
- `declared-vs-enforced` — caught F3 (a control the design specified and the
  build omitted) and drives P13's split of proven half from declared gap.
- `backlog-discipline` — every deferred finding leaves this design with a row of
  its own (PB-108…PB-114) rather than a sentence in a document nobody queries.
