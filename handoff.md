# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-06
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `1d05bfd` —
`fix: refuse a step edit that would flatten a branching diagram` (S11).
**Remote:** local `main` is **62 commits ahead** of `origin/main` (`2a84204`) as
of `1d05bfd`, and this file makes 63. **Do not push unless asked.** Measure the
count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S12** — step 7: one name, and gated like its neighbours.
`docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` § S12. The
design and review records that unlock it are committed; **S12 adds Pass 9**, and
the Sign-off becomes S4–S12.

S12 is the smallest slice left: two edits in two files, no API change, no new
component. Read § S12 below before starting — its test, as the plan writes it,
**cannot pass against its own step 1**.

This replaces the 2026-12-06 (`5d4b178`) handoff wholesale.

---

## What landed since `5d4b178`

| Commit | Slice | What |
|---|---|---|
| `1d05bfd` | **S11** | F2 containment. `bpmn_non_representable_nodes(xml)` in `process_model_router.py` lists what a straight line of steps cannot hold; the verdict rides on `ProcessModelResponse` as `stepsEditable` / `stepsBlockedReason`, so both the GET and `validate` carry it. The Steps tab disables add, move, delete, both output-binding controls, both problem-fix buttons and "Seed from baseline", and shows a warning banner with the server's own sentence. The two-tab caption now says both tabs write. New `services/api/tests/test_bpmn_step_guard.py` (six), `services/api/tests/test_process_model_steps_editable.py` (two) and `apps/web/lib/process/step-guard.test.ts` (three) |

**A mutation survived, and closing it found a real hole.** S11's web test first
asserted that `stepsDisabled` appeared at least nine times; ten minus one is
nine, so a control could be un-gated without the count moving. Replaced with a
per-control window scan over eight named handlers — which immediately failed on
the free-text output-binding `<Input>` (`process-model-workspace.tsx:529-537`),
which had **no `disabled` prop at all** and was not even gated on `busy`. A
count threshold is not a guard. This is the third slice running whose own
assertion had to be strengthened before it shipped.

**The trap the last handoff predicted was real.** Emptying `_NOT_FLOW_NODES`
reads `assert ['laneSet'] == []` — a guard that counts children of
`bpmn:process` instead of flow nodes blocks every diagram in the product.

**S11 is containment only.** `_persist_generated_bpmn` and `_seed_from_tasks`
are untouched. "Replace steps from diagram" still flattens, deliberately: it is
also the only way to resync steps after editing the diagram, so refusing it
would strand a gateway diagram. Both are on PB-111's row, with S9's dialog
wording named as part of it.

---

## Corrections to the previous handoff

1. **"60 commits ahead" is stale.** It is **62** at `1d05bfd`. Measure it.
2. **Numbers have moved.** Web suite **184 → 187**. API suite **404 → 412**
   (S11 adds eight). `tsc` **38** and `eslint` **543** unmoved;
   `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` now compares 420 files / 173 guardrails / 103 edges.**
4. **Review record line map moved.** Passes at `:58`, `:162`, `:299`, `:453`,
   `:566`, `:731`, `:907`, `:1048`; the real `## Sign-off` heading is now
   **`:1165`**. Trap 3 still applies with those numbers.
5. **Expect kg to stay at 420 after S12**, not rise: S12 adds no file if its
   tests go where § S12 below says they should.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for seven sessions; keep it that way.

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
  Postgres **5434**, Fuseki **3030**. With both up: **412 passed** (119s). Cold,
  every failure is a `psycopg` connection refusal: *service down*, not *code
  broken*. The exception is `services/api/tests/test_bpmn_step_guard.py`, which
  S11 proved runs with the database unreachable (6 passed against
  `OTS_DATABASE_URL=postgresql+psycopg://nobody:nobody@127.0.0.1:1/nope`).
- **Web suite: 187 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S12's tests belong in `apps/web/lib/nav-truth.test.ts`, which is
  already collected.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S11 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `1d05bfd`: `Unit (npm test) exit 0` (187 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`). **Clear `.next/dev/types` first** — trap 11.
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation.
- **Ruff: run it PINNED or it lies.** CI installs `ruff==0.15.20`
  (`ci-python-fastapi.yml:73`). Green at `1d05bfd`:
  ```bash
  uv run --with "ruff==0.15.20" -- ruff check .          # All checks passed!
  uv run --with "ruff==0.15.20" -- ruff format --check . # 166 files already formatted
  ```
  An unpinned `--with ruff` resolves 0.16.x and reports `Found 182 errors` /
  `6 files would be reformatted`. That is the ruff version, not the repo.
  **S12 touches no Python**, so `ruff check` is a formality this time — still
  run it. If a file ever needs formatting, format **that file by name**; never
  `ruff format .` across the repo.
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** returning `{"status":"ok","fuseki":true,"postgres":"ok"}`.
  Engagements: `eng-f27e122e` has a custom stream and three initiatives in two
  statuses; `eng-a774560a` has a 140-step `o2c` process model.
- **Playwright cannot run here.** `ots-keycloak-1` is stopped and `sso-required`
  fails closed without Keycloak on 8081 (`apps/web/playwright.config.ts:11-13`).
  Do not claim an e2e run. **S12 moves no selector:**
  `grep -rn "Sign-Off\|Sign-off" apps/web/e2e --include="*.ts"` returns nothing.
  Check it yourself rather than copying this line.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. S12's suggested subject is 49 — fine as written.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: header prose at `:18-19`, and the real heading, now **`:1165`**.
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
6. **`kg check` rewrites the fixture on EVERY run, green or stale**, and a
   mutation leaves a bumped mtime behind even after the content is restored. If
   a mutated file is NOT one your commit changes, set its mtime back
   (`touch -d "<the value already in the fixture>"`) before regenerating. S10
   had to; S11 did not, because its mutations only touched files it edits.
   **`git add` new files BEFORE running `kg check`** — it compares tracked files
   only, so an untracked test file reads as "matches" and then goes stale.
7. **Every changed gated path must be inside the design's scope globs.** Four
   refusals so far. S12 is clean: `lib/constants/navigation.ts`,
   `components/shell/engagement-stepper.tsx`, `app/engagements/**` and
   `lib/nav-truth.test.ts` are all IN.
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal** — and step 7's
   page lives at `app/engagements/[id]/review/page.tsx`, so this one bites
   directly. Import the gate and use `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.**
10. **Counting is not guarding, and neither is `includes`.** Three slices have
    now shipped an assertion that had to be strengthened: S9 asserted a label
    that was also its dialog title; S10 scoped a "no write" check to a whole
    JSX element and caught the wrong prop; S11 used a count threshold that a
    single un-gated control slipped past. **Name the things you mean, one by
    one, and mutate each one.**
11. **`tsc` reads 42, not 38, after a dev server has run.** `next dev` generates
    `apps/web/.next/dev/types/validator.ts` and `tsconfig.json` includes
    `.next/dev/types/**/*.ts`. `rm -rf apps/web/.next/dev/types` restores 38;
    `.next/` is gitignored (`apps/web/.gitignore:17`).
12. **`pytest -k <name>` with no match exits 5 and reads as "no tests
    collected".** Read the collected count, not the word "passed".
13. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file.

---

## S12 · what the plan says, and what has moved under it

Read § S12 of the plan; it is authoritative on steps and commit. Six things to
know first, all re-verified at `1d05bfd` by opening the files.

- **The plan's own test contradicts its own step 1, and this is the first thing
  to settle.** Step 1 sets step 7's `label` to **`"Review & Approve"`**. The
  review page's title is **`"Review and approve"`**
  (`app/engagements/[id]/review/page.tsx:28`). The plan's first test asserts the
  label *equals* the page title read as text. Those two strings are not equal,
  so the test as specified fails the moment step 1 lands. Pick one and say which
  in Pass 9. **The recommendation is to change the page title to
  `"Review & Approve"`** — every other stepper label is Title Case and uses an
  ampersand (`"Scope & Directory"`, `"Data Model & Graph"`), and
  `app/engagements/**` is in scope. Changing the label to sentence case instead
  would make step 7 the only lower-case label in the stepper.
- **Anchors, with two corrections.** `navigation.ts:90` is
  `label: "Sign-Off & Handoff"` — correct; the surrounding entry is `:87-94`,
  not the plan's `:88-95`. `engagement-stepper.tsx:109-113` is the `enabled`
  expression — correct as a **range**, but the plan quotes it as ONE line and it
  is formatted across five:
  ```tsx
  const enabled =
    item.step === "scope" ||
    item.step === "handoff" ||
    scopeReady ||
    isCurrent;
  ```
  A replace keyed on the single-line form will not match. `scopeReady` is
  `progress.scope ?? progress.streams` (`:92`).
- **PB-105 is at `docs/PRODUCT_BACKLOG.md:103`, not `:85`.** Line 85 is inside a
  different row. `:103` is the real row, it is **Open**, and it already records
  the "Review and approve" title from the 2026-11-23 step-6 browser pass — so
  the discrepancy above is a known one, not a new finding. The step-1 design
  defers step 7 at `.agent-rfc/designs/wizard-step1-scope-directory.md:199`
  (the plan says "`:197` region"), and that record's `:51` still reads
  `7. handoff — Sign-Off & Handoff`. It is a **landed** record for a different
  slice: leave it, and put the revert note on PB-105's row, which is what the
  done-when asks for.
- **A sibling the plan does not name, and the last three slices each had one.**
  Step 6's `continueLabel` is **`"Continue to Sign-Off"`**
  (`navigation.ts:83`) — the button at the bottom of the Initiatives screen,
  which was on screen during S10's walk. Rename step 7 and leave this, and the
  footer promises a screen the stepper no longer has. One occurrence in the
  whole app (`grep -rn "Continue to Sign-Off" apps/web`), pinned by no test and
  no spec. Rename it with step 7 or say in Pass 9 why not.
- **Nothing currently pins step 7's label, so the rename breaks no test.**
  `lib/nav-ia.test.ts:24,33,34` pins the `handoff` **step key** and its
  adjacency, not its label; `lib/nav-truth.test.ts:44` pins its href. Do **not**
  rename the `step` key — `normalizeWizardStep` (`navigation.ts:108-130`) maps
  `handoff`, `review` and `connectors` onto `"handoff"`, and PB-105 treats it as
  canonical.
- **`apps/web/lib/constants/navigation.test.ts` does not exist**, and neither
  does any stepper or shell test file — the plan's own `ls` check finds nothing
  (`ls apps/web/lib/*nav*.test.ts apps/web/lib/constants/*.test.ts` →
  `value-streams.test.ts`, `nav-ia.test.ts`, `nav-truth.test.ts`). S6 already
  settled this: navigation assertions go in **`apps/web/lib/nav-truth.test.ts`**,
  which owns "the navigation tells the truth" and already has its `src()`
  helper. Keep the plan's two test NAMES so its done-when stays checkable.

**Scope, checked with `pg._any(path, pg.design_scope(text))`:**

| Path | |
|---|---|
| `apps/web/lib/constants/navigation.ts` | **IN** |
| `apps/web/components/shell/engagement-stepper.tsx` | **IN** |
| `apps/web/app/engagements/[id]/review/page.tsx` | **IN** |
| `apps/web/lib/nav-truth.test.ts` | **IN** |
| `docs/PRODUCT_BACKLOG.md` | not gated |

**What the gating change does and does not reach.** Dropping
`item.step === "handoff" ||` gates the stepper **chip** only. The chip renders
as a `<Link>` when enabled and as plain markup when not
(`engagement-stepper.tsx:126-140`), so a disabled step leaves the tab order
with no `aria-disabled` — declare that, as S11 declared the same family.
`wizard-footer.tsx` is a **separate** path with its own `effectiveDisabled`
(`:110`), so check whether the footer still offers a route to step 7 before
claiming it is gated, and say which of the two you verified.

**The second test is the one with teeth.** "Only scope is reachable before scope
is ready" must exercise the enabled expression over all seven steps with
`scopeReady: false` and `isCurrent: false`, assert the step count is **7**
first, and assert **exactly one** is enabled. Then mutate: put
`item.step === "handoff" ||` back and watch it fail, and empty `WORKFLOW_STEPS`
and watch the count assertion fail. Per trap 10, assert the one enabled step is
**`scope`** by name, not merely that the count is one.

**The manual check is cheap here and worth doing.** Bring the stack up and look
at the stepper on an engagement where scope is not yet ready, then on one where
it is. `eng-a774560a` and `eng-f27e122e` both have scope done, so you will need
a fresh engagement to see the ungated state — create one through the UI rather
than writing to Postgres, and say in Pass 9 which engagement you used.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside them needs its own record
   (`agentsmith design new <slug> --scope …`), as PB-116 and PB-117 did. Answer
   **every** pillar in the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, and
   mutate every assertion — not a sample of them (trap 10).
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S12 is Pass 9**, and the
   Sign-off becomes S4–S12. The record's standing obligation:
   `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
   `matches-the-existing-component-language` must be **declared** — checked with
   what you actually looked at, or n/a with the reason. S12 renames a visible
   label and removes a step from the tab order, so **none of the three is n/a**.
   Name the `apps/web/node_modules/next/dist/docs/` guide you read
   (next@16.2.9), per `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — PB-105's row must record that the label reverts to
   "Sign-Off & Handoff" when the handoff route lands. That is in S12's
   done-when. Do not close PB-105.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved, after reading trap 6.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

**On the trailer rule, corrected in `895b3f8`.** `process_gate.py:417` is
`def trailer(...)` returning `found[-1]` — the **last** match. A second
`Design:` trailer is not refused, it is silently ignored. CI walks
`rev-list --reverse --no-merges base..head` (`:1209`), so a **merge commit is
skipped, not rejected**. Both are reasons to keep one slice per commit and not
to merge, but neither is a gate that stops you.

A docs-only follow-up (`docs/**`, `**.md`) is **not** gated and takes no
trailers; `cea162f`, `895b3f8`, `8055bab` and `5d4b178` are the examples.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
2. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. No slice owns
   it. Mint an id only if you intend to fix it. **S12 is the closest slice to it
   yet** — it is the same family as F13 — so if S12's thinking naturally covers
   it, say so rather than widening S12.
3. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5). Each
   scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no `tabIndex`,
   no `role`. Pre-existing, unfiled, owned by no slice.
4. **`DraftActionCard` over-claims and carries an unasserted hue** (Pass 7):
   `draft-action-card.tsx:23` says it is shared "for initiatives and solution
   options" but only the option card uses it, and `:40`'s
   `border-emerald-500/40` would trip `lib/shell-type.test.ts:15` if the file
   were in that test's list. Out of every current slice's scope. Unowned.
5. **An F7 residue in data, not copy** (Pass 7): the initiative linkage panel
   renders `Alignment 0/100`, built at `services/api/initiative_draft.py:181`.
   Out of scope; carried on PB-109's row.
6. **A private-name import across a scope boundary** (Pass 8): S11's guard reads
   `bpmn_utils._BPMN_NS` because `bpmn_utils.py` is outside this design's globs
   and a public alias could not be added there. Declared, not hidden.
7. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
8. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
9. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
10. **PB-109** stays Open, blocked on PB-108; owns S8's unlanded docstring and
    the F7 residue above.
11. **PB-061** stays Open for the mandatory rejection reason. S10 shipped the
    confirmation only; the owner's form (required category plus required free
    text, `docs/PRODUCT_BACKLOG.md:464`) needs a field no endpoint accepts.
12. **PB-105** is step 7 itself. S12 renames the label and gates the chip; the
    **handoff route is still not built**, and the row must say the name reverts
    when it lands.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns the id map.** Do not change `_persist_generated_bpmn`
  (`services/api/process_model_router.py:698-717`) or `_seed_from_tasks`
  (`:720`). S11 is containment only — it refuses a step edit, and preserves and
  recovers nothing. Its Sign-off says so, and so must any later one.
- **PB-110 owns initiative authoring.** S10 closed the reversible half only.
- **PB-105 owns the step-7 route.** S12 renames and gates; it must **not** build
  `/engagements/[id]/handoff`, and must not rename the `handoff` step key.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
