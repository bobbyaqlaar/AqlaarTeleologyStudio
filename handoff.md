# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-07
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `d8130d6` —
`fix: name step seven what its screen does, and gate it` (S12).
**Remote:** local `main` is **64 commits ahead** of `origin/main` (`2a84204`) as
of `d8130d6`, and this file makes 65. **Do not push unless asked.** Measure the
count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S13** — presenter: give keyboard users their keys back, and the
stage its room. `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`
§ S13. The design and review records that unlock it are committed; **S13 adds
Pass 10**, and the Sign-off becomes S4–S13.

**S13's step 1 is struck in the plan and is genuinely already done** — but two
of its three Tests bullets depend on that struck step, and a third asserts a
floor the codebase cannot meet. Read § S13 below before starting.

This replaces the 2026-12-06 (`3222ca7`) handoff wholesale.

---

## What landed since `3222ca7`

| Commit | Slice | What |
|---|---|---|
| `d8130d6` | **S12** | F13, F14. Step 7 is `"Review & Approve"` / `"Review"` and the review page titles itself the same, pinned equal by a test; step 6's Continue says `"Continue to Review"`. `isWizardStepReachable(step, { scopeReady, isCurrent })` lifts the enabled rule out of the stepper, which held it inline and untestable, and step 7 now gates on `scopeReady` like steps 2–6. The `handoff` step key is unchanged. Two tests added to the existing `apps/web/lib/nav-truth.test.ts` |

**S12 resolved two contradictions inside its own plan section**, both recorded
in Pass 9. Its step 1 sets the label to `"Review & Approve"` while its first
test asserts that label equals the page title, which read `"Review and
approve"` — the page title moved, because every other stepper label is Title
Case with an ampersand. And its step 1 asks for a comment quoting the old label
while its done-when greps that same file for exactly that string — the comment
points at PB-105's row, which now carries the three exact strings to restore.

**One mutation reported "survived" because the mutation was wrong**, not the
test: it commented out a brace and left a valid array element, so it changed
nothing. Re-run as a real deletion of step 7's entry it fires with
`expected: 7, actual: 6`. A mutation that does not mutate is not evidence in
either direction.

---

## Corrections to the previous handoff

1. **"62 commits ahead" is stale.** It is **64** at `d8130d6`. Measure it.
2. **Numbers have moved.** Web suite **187 → 189**. API suite unchanged at
   **412** — S12 changed no Python. `tsc` **38** and `eslint` **543** unmoved;
   `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` still compares 420 files / 173 guardrails / 103 edges.** S12
   added no file, as predicted; only four `last_modified` values moved.
4. **Review record line map moved.** Passes at `:58`, `:162`, `:299`, `:453`,
   `:566`, `:731`, `:907`, `:1048`, `:1165`; the real `## Sign-off` heading is
   now **`:1279`**. Trap 3 still applies with those numbers.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for eight sessions; keep it that way.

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
  Postgres **5434**, Fuseki **3030**. With both up: **412 passed**. Cold, every
  failure is a `psycopg` connection refusal: *service down*, not *code broken*.
  The exception is `services/api/tests/test_bpmn_step_guard.py`, which S11
  proved runs with the database unreachable. **S13 touches no Python at all** —
  run the suite anyway, to show it changed nothing.
- **Web suite: 189 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S13's new tests go in `apps/web/lib/workshop/` (exists) and
  `apps/web/lib/a11y/` (does **not** exist yet — one level deep, so creating it
  is enough).
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S12 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `d8130d6`: `Unit (npm test) exit 0` (189 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`). **Clear `.next/dev/types` first** — trap 11.
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation.
- **Ruff: run it PINNED or it lies.** CI installs `ruff==0.15.20`
  (`ci-python-fastapi.yml:73`). Green at `d8130d6`:
  ```bash
  uv run --with "ruff==0.15.20" -- ruff check .          # All checks passed!
  uv run --with "ruff==0.15.20" -- ruff format --check . # 166 files already formatted
  ```
  An unpinned `--with ruff` resolves 0.16.x and reports `Found 182 errors` /
  `6 files would be reformatted`. If a file ever needs formatting, format
  **that file by name**; never `ruff format .` across the repo.
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** returning `{"status":"ok","fuseki":true,"postgres":"ok"}`. If the
  web server was left running from an earlier session, `preview_start` reports
  `reused` and you may get a stale 500 — reload once the API is healthy, and
  read the console carefully: errors tagged *"from an earlier page load"* are
  that stale server, not your slice.
  **The presenter needs a session with slides**: `/engagements/<id>/workshop`,
  reached from the header's "Present". `eng-a774560a` and `eng-f27e122e` both
  have scope and processes loaded.
- **Playwright cannot run here.** `ots-keycloak-1` is stopped and `sso-required`
  fails closed without Keycloak on 8081 (`apps/web/playwright.config.ts:11-13`).
  Do not claim an e2e run. **S13 moves no selector:** the only spec that reaches
  the presenter is `e2e/lib/demo-recording-flow.ts`, which asserts the URL
  (`:168`) and the text "Stakeholder workshop" (`:174`) and touches no rail.
  Check it yourself rather than copying this line.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. **S13's suggested subject is 66** — inside the limit, but it
   describes the struck step 1 as well as the live work; see § S13.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: header prose at `:18-19`, and the real heading, now **`:1279`**.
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
   (`touch -d "<the value already in the fixture>"`) before regenerating.
   **`git add` new files BEFORE running `kg check`** — it compares tracked files
   only, so an untracked test file reads as "matches" and then goes stale.
   S13 adds two or three test files, so expect **422 / 173 / 103** or similar.
7. **Every changed gated path must be inside the design's scope globs.** Four
   refusals so far. S13 is clean: every file it touches is IN (table in § S13).
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**. Import the gate
   and use `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.** S13's
   third test is allowed an allowlist "by exact path only, with a reason" — run
   the mutation that empties it before trusting any entry.
10. **Counting is not guarding, and neither is `includes`.** Three slices have
    shipped an assertion that had to be strengthened: S9 asserted a label that
    was also its dialog title; S10 scoped a "no write" check to a whole JSX
    element and caught the wrong prop; S11 used a count threshold a single
    un-gated control slipped past. **Name the things you mean, one by one, and
    mutate each one.** And check your mutation actually mutates — S12's did not,
    once.
11. **`tsc` reads 42, not 38, after a dev server has run.** `next dev` generates
    `apps/web/.next/dev/types/validator.ts` and `tsconfig.json` includes
    `.next/dev/types/**/*.ts`. `rm -rf apps/web/.next/dev/types` restores 38;
    `.next/` is gitignored (`apps/web/.gitignore:17`).
12. **`pytest -k <name>` with no match exits 5 and reads as "no tests
    collected".** Read the collected count, not the word "passed".
13. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file. S13's icon-button sweep walks
    `components/**`, so it does not hit this — but it DOES read
    `components/ui/button.tsx`, which defines the variants rather than using
    them.

---

## S13 · what the plan says, and what has moved under it

Read § S13 of the plan; it is authoritative on steps and commit. Seven things
to know first, all re-verified at `d8130d6` by opening the files or running the
code.

- **Step 1 is struck, and it really is done.** `git log --oneline -1 --
  apps/web/lib/workshop/key-intent.ts` → `b667baa fix: leave Space and the
  arrows to the focused control`. `apps/web/lib/workshop/key-intent.ts` (2740
  bytes) and `key-intent.test.ts` (5505 bytes) are both on `main`, and the
  handler calls `workshopKeyIntent` at `workshop-workspace.tsx:192` before any
  `preventDefault` (`:196`). **PB-063 is ALREADY ARCHIVED** at
  `docs/PRODUCT_ARCHIVE.md:179`, dated 2026-11-25. So S13's done-when clause
  "**PB-063** is archived with this evidence" needs **no action** — verify it,
  say so, and do not re-archive or re-open it.
- **The plan's own evidence bullet for the handler is stale.** It says
  `:185-205` "exempts only `target.tagName === "TEXTAREA"` and `"INPUT"`". That
  describes the pre-`b667baa` code. It is not what is there. Do not quote it in
  Pass 10 as if it were current.
- **The first Tests bullet is moot, and writing it would be a second copy.** It
  asks you to "extract the predicate into an exported pure function in
  `apps/web/lib/workshop/` so it can be tested", then add
  `apps/web/lib/workshop/key-handler.test.ts` with two named tests. That
  extraction IS `key-intent.ts`, and `key-intent.test.ts` already covers it in
  164 lines. A new `key-handler.test.ts` would be a third and fourth copy of the
  same boilerplate (`no-redundant-artifacts`, `search-before-writing`). Say so
  in Pass 10 and leave it. **That leaves S13 two real steps: F16 and F17.**
- **The third test's floor is impossible.** It says to find
  `<Button size="icon"` occurrences under `apps/web/components/**` and "assert
  the match count is ≥10 first". **The real count is 5**, and exactly **one**
  lacks `aria-label`. A `>= 10` floor fails on arrival. Pick a floor the tree
  can meet (4 is well under 5 and well over zero) and say in Pass 10 that you
  moved it and why. Measured with a script that reads each `<Button …>` opening
  tag, brace-aware, over every `.tsx` under `components/`:
  ```
  size=icon buttons: 5 | without aria-label: 1
     components/process-model/process-model-workspace.tsx:918
  ```
  Note the sweep's real limit while you are there: it catches only
  `<Button size="icon">`. An icon-only control written as a bare `<button>` or
  with a size class instead of the variant is invisible to it. Do not let the
  test's name over-claim what it checks.
- **F17's line has moved by ninety lines.** The plan says
  `process-model-workspace.tsx:827-829`. The unlabelled `X` is at **`:918`** —
  S9 and S11 both added to that file. Its siblings at `:474`, `:479`, `:482`
  and `:976` all carry labels (`"Move up"`, `"Move down"`, `"Remove step"`,
  `"Remove global"`), so the omission reading is right.
- **The Ask rail is `:794`, and the plan contradicts itself about it.** Its
  agenda-rail bullet says "(the Ask rail is `:794` and the parking lot
  `:811-819`)" and its very next bullet says "`:797` Ask rail". `:794` is
  correct: `<aside className="hidden w-80 shrink-0 overflow-hidden border-l
  border-border p-3 xl:block">`. The agenda rail is `:684` (`hidden w-56 …
  lg:block`) exactly as the plan says. The parking lot is `{showParkingLot ? (`
  at `:811` with its `<aside className="w-80 …">`, **no breakpoint**, at `:812`
  — not the `:814-822` the plan gives.
- **The sibling the plan does not name, and the fifth slice running to have
  one.** The **agenda rail** has no toggle either: `:684` hides it below `lg`
  (1024px) with no alternative entry point, which is the same defect as the Ask
  rail one breakpoint lower. The plan's F16 names only the Ask rail. Fix both or
  say in Pass 10 why only one — do not leave it unmentioned.

**The toggle precedent to copy** is the parking-lot button at `:637-646`:
`<Button size="sm" variant={showParkingLot ? "default" : "outline"}
className="gap-1.5">` with an icon, a word, and a count in parentheses when
non-zero. The Ask rail has a count to show — `AskPanel` already receives
`ask.remaining` and `ask.queue` (`:795-806`).

**Scope, checked with `pg._any(path, pg.design_scope(text))`:**

| Path | |
|---|---|
| `apps/web/components/workshop/workshop-workspace.tsx` | **IN** |
| `apps/web/components/process-model/process-model-workspace.tsx` | **IN** |
| `apps/web/lib/workshop/rails.test.ts` | **IN** |
| `apps/web/lib/a11y/icon-button-labels.test.ts` | **IN** |
| `apps/web/lib/workshop/key-intent.ts` | **IN** (read only — step 1 is done) |

**PB-093 is Open** at `docs/PRODUCT_BACKLOG.md:124` — projector-safe theme,
large type, labelled controls. F16 is the *reachability* defect and is distinct
from it. The plan asks you to say in the commit body that PB-093 stays open;
that is still true and still needed.

**Do not restate the review's "roughly 400px of stage" as measured.** The plan
says so itself: that number is computed from Tailwind classes, not read off a
rendered page. If you want a stage width, measure it in the browser and say
which widths you measured at.

**Group 5 is where S13 can go wrong quietly.** All three unverifiable levers are
the subject of this slice, so none of them can be `n/a`. The plan spells out the
only two acceptable outcomes: walk the presenter at **1280px and 1440px** and
record what you saw, or write the gap verbatim —
``[x] gap: keyboard and viewport levers not walked — no renderer in `npm test`,
screen not opened``. An unchecked lever and a satisfied one must not read the
same way.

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
   and rewrite `## Sign-off` to the cumulative state. **S13 is Pass 10**, and
   the Sign-off becomes S4–S13. Name the
   `apps/web/node_modules/next/dist/docs/` guide you read (next@16.2.9), per
   `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — PB-063 is already archived; verify, do not touch. PB-093 stays
   Open and the commit body says so. Check an id exists before citing it.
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
trailers; `cea162f`, `895b3f8`, `8055bab`, `5d4b178` and `3222ca7` are the
examples.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
2. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. S12 was the
   closest slice to it and did **not** widen to cover it. No slice owns it; mint
   an id only if you intend to fix it.
3. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5). Each
   scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no `tabIndex`,
   no `role`. Pre-existing, unfiled, owned by no slice. **S13 is the keyboard
   slice** — if its thinking naturally covers this, say so rather than widening
   S13.
4. **Gated stepper chips carry no `aria-disabled`** (Pass 9). Steps 2–7 render
   as `<div>`s, so a screen-reader user is told nothing about why step 7 is
   absent. Pre-existing treatment of steps 2–6, extended to 7 by S12.
5. **`DraftActionCard` over-claims and carries an unasserted hue** (Pass 7).
   Out of every current slice's scope. Unowned.
6. **An F7 residue in data, not copy** (Pass 7): `Alignment 0/100`, built at
   `services/api/initiative_draft.py:181`. Carried on PB-109's row.
7. **A private-name import across a scope boundary** (Pass 8): S11's guard reads
   `bpmn_utils._BPMN_NS`. Declared, not hidden.
8. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
9. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
10. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
11. **PB-109** stays Open, blocked on PB-108. **PB-061** stays Open for the
    mandatory rejection reason. **PB-105** stays Open — the `/handoff` route is
    still not built, and its row now carries the three exact strings S12 renamed.
12. **PB-093** stays Open — projector-safe theme and large type. S13's F16 is
    reachability, not theme; do not let one close the other.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns the id map.** Do not change `_persist_generated_bpmn`
  (`services/api/process_model_router.py:698-717`) or `_seed_from_tasks`
  (`:720`). S11 is containment only.
- **PB-110 owns initiative authoring.** S10 closed the reversible half only.
- **PB-105 owns the step-7 route.** S12 renamed and gated; it built nothing.
- **PB-063 is CLOSED and archived.** Do not reopen it, and do not write a second
  key predicate beside `lib/workshop/key-intent.ts`.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
