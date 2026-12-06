# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-06
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `cbf8c94` —
`fix: let a dismissed initiative come back, and confirm the dismissal` (S10).
**Remote:** local `main` is **60 commits ahead** of `origin/main` (`2a84204`) as
of `cbf8c94`, and this file makes 61. **Do not push unless asked.** Measure the
count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S11** — stop the Steps tab from flattening a diagram it cannot
represent. `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`
§ S11. The design and review records that unlock it are committed; **S11 adds
Pass 8**, and the Sign-off becomes S4–S11.

S11 is the first slice since S4 whose main edit is **server-side**, and the
first whose tests need **no running Postgres** (measured — see § S11).

This replaces the 2026-12-06 (`8055bab`) handoff wholesale.

---

## What landed since `8055bab`

| Commit | Slice | What |
|---|---|---|
| `cbf8c94` | **S10** | F6's reversible half + PB-061's confirmation. `initiative-card.tsx` gates on `canEdit` alone: draft keeps Accept/Dismiss, **accepted** offers "Return to draft", **dismissed** offers "Restore", both from a `RETURN_LABEL` keyed on `Exclude<SolutionStatus, "draft">`. `initiatives-workspace.tsx` puts Dismiss behind a confirm and moves the write into the dialog; the success banner reads from `STATUS_BANNER`, a `Record<SolutionStatus, …>`, so a restore cannot report itself as a dismissal. New `apps/web/lib/initiatives/status-transitions.test.ts` (two) and `services/api/tests/test_initiative_status.py` (three) |

**The API needed no change, and that was the finding.** `set_initiative_status`
validates against `OPTION_STATUSES` (`solutions_router.py:237`), which has
always held `draft`, and `solutions-service.ts:42` already typed the argument as
`SolutionStatus`. The restriction lived in one line — the old
`initiatives-workspace.tsx:161`. S10's three API tests were green the first time
they ran; mutation 10 (`OPTION_STATUSES - {"draft"}`) is what shows they can
fail.

**S10 refused the plan's step 4 on scope**, the fourth such refusal under this
design. The sibling gate is **not** in `solution-option-card.tsx` — that file
holds none — but in `components/shared/draft-action-card.tsx:64`, outside the 17
globs. Left unchanged, which is what step 4 itself instructs.

**S10 did not copy S9's dialog wording, on purpose.** After S10 a dismissal
*is* undoable, so "cannot be undone" would have been a lie on screen. What
cannot be undone is the narrative (PB-110), and the body says that instead.

---

## Corrections to the previous handoff

1. **"58 commits ahead" is stale.** It is **60** at `cbf8c94`. Measure it.
2. **Numbers have moved.** Web suite **182 → 184**. API suite **401 → 404**
   (S10 adds three). `tsc` **38** and `eslint` **543** unmoved;
   `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` now compares 417 files / 173 guardrails / 102 edges.**
4. **Review record line map moved again.** Passes at `:58`, `:162`, `:299`,
   `:453`, `:566`, `:731`, `:907`; the real `## Sign-off` heading is now
   **`:1048`**. Trap 3 still applies with those numbers.
5. **Trap 6 was wrong in one word.** `kg check` rewrites the fixture **even on
   a green run**, not only on a stale one. See trap 6 below — it now matters,
   because mutation testing bumps mtimes.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for six sessions; keep it that way.

---

## Tests & environment

```bash
cd apps/web && npm test
```
```bash
uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
```

Authoritative list: `docs/review-levers.md` § **Repo gates**, corrected by S3 and
again by S5.

- **The API suite needs services up:** `docker compose up -d postgres fuseki` —
  Postgres **5434**, Fuseki **3030**. With both up: **404 passed** (110s). Cold,
  every failure is a `psycopg` connection refusal: *service down*, not *code
  broken*. **S11's own three tests are the exception** — see § S11.
- **Web suite: 184 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S11 adds no web test file; its new test is Python.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S10 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `cbf8c94`: `Unit (npm test) exit 0` (184 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`). **Clear `.next/dev/types` first** — trap 11.
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation. S11 touches Python mostly; the plan's own
  `grep -c "error TS"` row says `<= 45`, which is **stale** — the baseline has
  been 38 since PB-117. Use the ratchet step, not that number.
- **Ruff: run it PINNED or it lies.** CI installs `ruff==0.15.20`
  (`ci-python-fastapi.yml:73`). Green at `cbf8c94`:
  ```bash
  uv run --with "ruff==0.15.20" -- ruff check .          # All checks passed!
  uv run --with "ruff==0.15.20" -- ruff format --check . # 164 files already formatted
  ```
  An **unpinned** `--with ruff` resolves 0.16.x and reports `Found 182 errors` /
  `6 files would be reformatted`. That is the ruff version, not the repo.
  **S11 is a Python slice — run both, not just pytest.**
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** returning `{"status":"ok","fuseki":true,"postgres":"ok"}`.
  Engagements: `eng-f27e122e` has a custom stream **and** three initiatives in
  two different statuses (S10 used it). `eng-a774560a` has neither.
- **Playwright cannot run here.** `ots-keycloak-1` is stopped and `sso-required`
  fails closed without Keycloak on 8081 (`apps/web/playwright.config.ts:11-13`).
  Do not claim an e2e run. Two specs drive the Steps tab —
  `e2e/process-actor-method.spec.ts` and `e2e/p0-scope-gates.spec.ts` — so
  **read them before S11 disables a control**, even though you cannot run them.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. S11's suggested subject is 57 — fine as written.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: header prose at `:18-19`, and the real heading, now **`:1048`**.
   Splitting on `text.index("## Sign-off")` truncates the file and **silently
   deletes the earlier passes**. Split by line number, or on the last
   occurrence. S8 did this and had to `git checkout --` the record and redo it.
4. **Check the record with the gate, not by eye:**
   ```python
   import sys, pathlib
   sys.path.insert(0, '/Users/mac/.agent-framework/scripts')
   import process_gate as pg
   root = pathlib.Path('.')
   cfg, _ = pg._worktree_config(root)          # returns (Config, errors)
   reg, _ = cfg.load_registry(pg._worktree_reader(root))
   pg.check_review(pathlib.Path('.agent-rfc/reviews/workshop-journey-remediation.md')
                   .read_text(), reg, cfg.registry_declared)   # [] means clean
   ```
   Trap 3 shows up here as `["records no passes ('## Pass N — findings: K')"]`.
5. **`git checkout --` cannot restore a mutation to a NEW file.** An untracked
   file is not in the index. Copy it to the scratchpad first and copy back.
6. **`kg check` rewrites the fixture on EVERY run, green or stale** — and
   mutation testing poisons it. A mutation rewrites a file and restores its
   *content*, but the mtime stays bumped, so the regenerated fixture proposes
   `last_modified` churn on files your commit does not change. S10 set those
   mtimes back (`touch -d "<the value already in the fixture>"`) before
   regenerating, so the committed fixture holds only real changes. Expect
   **418 / 173 / 102** after S11 adds its test file.
7. **Every changed gated path must be inside the design's scope globs.** Four
   refusals so far: S8's step 5, S10's step 4, and two earlier. S11 is clean on
   this — every file it edits is IN. See the table in § S11.
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**. Import the gate
   and use `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.** Run the
   mutation that empties the allowlist — it tells you which entries are real.
10. **A positive `includes` assertion is weaker than it looks, and so is a
    negative one that is scoped too wide.** S9's first draft asserted a label
    that was also the dialog title, so renaming the button left it green. S10's
    first draft asserted "no write" across the whole `<InitiativeCard>` element
    and so caught `onAccept` instead of `onDismiss`. **Both were corrected after
    the implementation landed, which means both needed a mutation to prove the
    correction.** A fixed assertion is worth nothing until it has failed.
11. **`tsc` reads 42, not 38, after a dev server has run.** `next dev` generates
    `apps/web/.next/dev/types/validator.ts` and `tsconfig.json` includes
    `.next/dev/types/**/*.ts`. `rm -rf apps/web/.next/dev/types` restores 38;
    `.next/` is gitignored (`apps/web/.gitignore:17`), so nothing dirties the
    tree. Prove it rather than assume: the sorted error sets with and without
    your slice should be identical.
12. **`pytest -k <name>` with no match exits 5 and says so quietly.** Before
    S10, `-k initiative_status` read `no tests collected (401 deselected)`,
    exit 5 — and the plan's "expect: all selected tests pass" is vacuously true
    on an empty selection. S11's command names a **file**, not a `-k`, so this
    one does not bite; read the collected count anyway.
13. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file.

---

## S11 · what the plan says, and what has moved under it

Read § S11 of the plan; it is authoritative on steps, tests and commit. Eight
things to know first, all re-verified at `cbf8c94` by opening the files or by
running the code.

- **Every API anchor is correct.** `_persist_generated_bpmn` is called at
  `:573` (`add_step`, defined `:541`), `:605` (`update_step`, `:582`), `:627`
  (`delete_step`, `:614`) and `:793` (inside `_seed_from_tasks`, `:720`), and is
  itself `:698-717` with the docstring the plan quotes. `process_model_bpmn.py`
  `:17-27` is `generate_bpmn`, `:21` emits `f"Step_{_safe(s['id'])}"`, and it
  delegates to `linear_bpmn.render_linear_bpmn_xml`. `process_router.py:60` is
  the `Field(alias=…)` convention to copy.
- **Three frontend anchors have drifted, two of them because of THIS session.**
  `process-workspace.tsx`'s `elementMeta` reads are at **`:240-246`**, not
  `:231-237` — S9 added the dialog import block above them.
  `workshop-workspace.tsx` reads it at **`:116`**, not `:115`.
  `process_router.py`'s `meta[element_id] = entry` is at **`:232`**, one line
  past the plan's `:189-231`. `stored-tasks.ts:37` is correct.
- **The plan overstates the breakage, and the precise version matters.**
  `Step_{_safe(id)}` is **deterministic from the step id**, so regenerating
  after an ordinary add/update/delete yields the *same* element ids for steps
  that kept their ids — their meta still resolves. What actually breaks is
  (a) anything the generator does not emit at all, which is every gateway,
  branch and message flow, and (b) a diagram whose ids were never `Step_*` in
  the first place. Baseline BPMN uses `Task_7_2_1`-style ids
  (`grep -rho 'bpmn:task id="[^"]*"' data/baselines`), so **the first step edit
  after a baseline load orphans every tag on the diagram**. PB-111's row says
  the shape is `Step_step-*`; measured, it is `Step_step_a7f3` — `_safe` turns
  the hyphen into an underscore too.
- **There is no existing all-flow-nodes parser to reuse, and the one file that
  looks like its home is OUT of scope.** `bpmn_utils.py` exposes only
  `extract_tasks` / `extract_baseline_task_units`; its ElementTree walk
  (`_extract_tasks_with_lanes`, `:48-72`) is private and returns tasks only.
  `services/api/bpmn_utils.py` is **not** in the 17 globs. So read it, copy the
  `_BPMN_NS` constant and the `root.find(process)` shape into the helper the
  plan asks you to put **in `process_model_router.py`** (IN scope), and do not
  edit `bpmn_utils.py`. "Do not add a parser" means do not add a second XML
  library or a regex of your own, not that a reusable function already exists.
- **The obvious first implementation of the guard blocks EVERY diagram.**
  Measured on a freshly generated one-step diagram, the children of
  `bpmn:process` are `laneSet ×1, startEvent ×1, task ×1, endEvent ×1,
  sequenceFlow ×2`. A helper written as *"any child that is not task /
  startEvent / endEvent"* returns `True` for a straight line, because of
  `laneSet` and `sequenceFlow`. Match on **flow nodes**, not on every child.
  The plan's `test_a_linear_diagram_is_editable` is precisely the test that
  catches this, which is why it is listed first.
- **Globals must stay editable; the plan's "disable add, update, move and
  delete" must not be read as covering them.** `add_global` (`:635`) and
  `delete_global` (`:663`) do **not** call `_persist_generated_bpmn` — only the
  three step routes and `_seed_from_tasks` do. Disabling the globals panel
  would block two controls that cannot flatten anything. Note too that "move"
  is implemented as two `updateStep` calls
  (`process-model-workspace.tsx:257,260`), so it is already covered by the
  update route.
- **The sibling the plan does not name, and S9 and S10 each had one.**
  `seed_from_process` (`:844`) and `seed_from_baseline` (`:800`) both run
  `_seed_from_tasks` → `_persist_generated_bpmn` at `:793`. "Replace steps from
  diagram" — the button S9 put behind a confirm, in
  `process/process-workspace.tsx` — is therefore the **most** flattening of the
  lot, and S11's guard as written does not cover it. Decide deliberately:
  guard it too, or say in Pass 8 that the slice covers the three step routes
  only. Do not leave it unmentioned.
- **The plan's `tsc` expectation is stale.** `# expect: <= 45` predates
  PB-117, which lowered the baseline to **38**. Run the ratchet step; 45 would
  pass a regression.

**Where the new fields go.** `ProcessModelResponse` is `process_model_router.py:156`
(`steps`, `globals`, `problems`), built by `_build_response` (`:425`), which
already holds `session` and so can read `ProcessStateRow.bpmn_xml` itself. Note
that **two** endpoints return it — `get_process_model` (`:495`) and `validate`
(`:505`) — so one edit changes both payloads. Client-side the type is
`ProcessModel` (`apps/web/lib/types/index.ts:156`) and the reader is
`process-model-service.ts:15`; both are IN scope.

**Scope, checked with `pg._any(path, pg.design_scope(text))`:**

| Path | |
|---|---|
| `services/api/process_model_router.py` | **IN** |
| `services/api/tests/test_bpmn_step_guard.py` | **IN** |
| `apps/web/components/process-model/process-model-workspace.tsx` | **IN** |
| `apps/web/components/process/process-unified-workspace.tsx` | **IN** |
| `apps/web/components/bpmn/bpmn-editor.tsx` | **IN** |
| `apps/web/lib/types/index.ts` | **IN** |
| `apps/web/lib/api/process-model-service.ts` | **IN** |
| `services/api/bpmn_utils.py` | **OUT** |
| `services/api/process_model_bpmn.py` | **OUT** |
| `services/api/linear_bpmn.py` | **OUT** |

Every file S11 edits is IN. The three OUT files are reads only — if S11 turns
out to need an edit in any of them, **stop and say so before editing**.

**The tests really do run with Postgres down, and that is measured, not
assumed.** `services/api/tests/conftest.py` only fixes `sys.path` — there is no
session DB fixture — and `db.py:37`'s `create_engine` is lazy, so importing the
router opens no connection. Proved by importing `process_model_router` with
`OTS_DATABASE_URL` pointed at a dead port: *import OK with no reachable
Postgres*. Say this in Pass 8; it is the first slice since S4 that a cold
machine can verify.

**For the manual check you need a stored diagram with a gateway**, and drawing
one in the modeler is the slow way. `PUT /api/v1/process/{engagement}/{stream}`
(`process_router.py:156`, `SaveXmlRequest` at `:63`) takes XML directly — save a
copy of a generated diagram with one `<bpmn:exclusiveGateway>` spliced in, then
open the Steps tab and look. Restore the stream afterwards, as S9 and S10 both
did with the state they disturbed.

**PB-111's row already names the id-map work** (`docs/PRODUCT_BACKLOG.md:73`,
with the `Task_*` → `Step_*` renumbering spelled out). S11's done-when asks for
it to be *in the backlog*, not created — verify and date it, do not mint a
second row. And **do not touch `_persist_generated_bpmn`'s overwrite**: step 4
says so, `docs/PRODUCT_ARCHIVE.md`'s PB-022 records the Steps→BPMN write as
intended, and changing it is a contract decision.

**One qualifier the plan's evidence omits.** `bpmn-editor.tsx:62-64` reads
`readOnly ? new NavigatedViewer(…) : new BpmnModeler(…)` — the full gateway
palette is for editors only, not for every viewer of the tab.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside them needs its own record
   (`agentsmith design new <slug> --scope …`), as PB-116 and PB-117 did. Answer
   **every** pillar in the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, and
   run the mutations that prove each guard and each assertion is real
   (trap 10). S11's `test_the_guard_can_fail` is the plan asking for this in
   the test file itself — it is not a substitute for mutating the helper.
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S11 is Pass 8**, and
   the Sign-off becomes S4–S11. The record's standing obligation:
   `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
   `matches-the-existing-component-language` must be **declared** — checked with
   what you actually looked at, or n/a with the reason. S11 adds a banner and
   disables controls, so **none of the three is n/a**: a disabled control that
   gives no reason is the defect, not the fix. Name the
   `apps/web/node_modules/next/dist/docs/` guide you read (next@16.2.9), per
   `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — archive with date and evidence; dated close sentence; remove
   the open row. Check an id exists before citing it; F8 has **no** backlog row.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved, after reading trap 6.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

**On the trailer rule, corrected in `895b3f8` and repeated because three
handoffs got it wrong.** `process_gate.py:417` is `def trailer(...)` returning
`found[-1]` — the **last** match. A second `Design:` trailer is not refused, it
is silently ignored. CI walks `rev-list --reverse --no-merges base..head`
(`:1209`), so a **merge commit is skipped, not rejected**. Both are reasons to
keep one slice per commit and not to merge, but neither is a gate that stops
you. Do not rely on being caught.

A docs-only follow-up (`docs/**`, `**.md`) is **not** gated and takes no
trailers; `cea162f`, `895b3f8` and `8055bab` are the examples.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
2. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. Still there.
   No slice owns it. Mint an id only if you intend to fix it.
3. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5).
   Each scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no
   `tabIndex`, no `role`. Pre-existing, unfiled, owned by no slice.
4. **`DraftActionCard` over-claims and carries an unasserted hue** (Pass 7):
   `draft-action-card.tsx:23` says it is shared "for initiatives and solution
   options" but only the option card uses it, and `:40`'s
   `border-emerald-500/40` would trip `lib/shell-type.test.ts:15` if the file
   were in that test's list. Out of every current slice's scope. Unowned.
5. **An F7 residue in data, not copy** (Pass 7): the initiative linkage panel
   renders `Alignment 0/100`, built at `services/api/initiative_draft.py:181`.
   S8's grep could not see it. Out of scope; now carried on PB-109's row.
6. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
7. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
8. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
9. **PB-109** stays Open, blocked on PB-108; it now owns both S8's unlanded
   docstring and the F7 residue above.
10. **PB-061** stays Open for the mandatory rejection reason. S10 shipped the
    confirmation only; the owner's form (required category plus required free
    text, `docs/PRODUCT_BACKLOG.md:464`) needs a field no endpoint accepts.
    Two honesty defects on the same router belong with that work:
    `require_consultant`'s 403 reads "Only consultants may accept or dismiss
    initiatives" (a restore is neither), and `record_audit` writes
    `action="initiative.draft"` for a restore.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns the id map, and S11 must not start it.** Do not change
  `_persist_generated_bpmn` (`services/api/process_model_router.py:698-717`) or
  `_seed_from_tasks` (`:720`). S11 is the containment half of F2 — it refuses
  the edit; it does not carry `element_meta` across. The Sign-off must say so
  explicitly, as S9's did, so it cannot be read as recovery.
- **PB-110 owns initiative authoring.** S10 closed the reversible half only:
  there is still no way to write or amend an initiative.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
