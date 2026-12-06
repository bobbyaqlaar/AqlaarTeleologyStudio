# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-06
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `5924dfe` —
`fix: confirm before replacing steps or removing one` (S9).
**Remote:** local `main` is **58 commits ahead** of `origin/main` (`2a84204`) as
of `5924dfe`, and this file makes 59. **Do not push unless asked.** Measure the
count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S10** — give a dismissed initiative a way back, and make Dismiss
confirm. `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md`
§ S10. The design and review records that unlock it are committed; **S10 adds
Pass 7**, and the Sign-off becomes S4–S10.

This replaces the 2026-12-06 (`895b3f8`) handoff wholesale.

---

## What landed since `cea162f`

| Commit | Slice | What |
|---|---|---|
| `895b3f8` | — | Docs only. The handoff that pointed at S9 |
| `5924dfe` | **S9** | F8 containment: three destructive process controls now confirm first, and each write is lifted out of its click handler so only the dialog can reach it. `process-workspace.tsx` — **"Refresh steps from diagram" → "Replace steps from diagram"** behind a confirm, and its two banner strings renamed with it; `process-model-workspace.tsx:447` per-step delete confirms, naming the step; `process-model-workspace.tsx:879` "Remove global" confirms too. New `apps/web/lib/process/destructive-controls.test.ts`; e2e selector moved in `e2e/process-actor-method.spec.ts:46` |

**S9 did two things its plan does not list**, both found by the sibling sweep
and both in scope: the **third** bare destructive control (`Remove global`,
`deleteGlobal` at `:638`) — the new test's own name was false while it was
unguarded — and the **second** e2e selector, which would have gone red on the
rename. Expect the same shape in S10; see § S10 below, where the sweep has
already found two.

**S9 departed from the plan's Tests block, deliberately.** The plan asks for a
`DialogTrigger`/`Dialog` nesting assertion. This app does not use
`DialogTrigger` for destructive confirms — one file in the whole repo imports it
(`components/engagements/create-engagement-dialog.tsx`, a *create*). The test
asserts the stronger honest thing instead: no destructive call within 160
characters of an `onClick`, plus `<Dialog` and `cannot be undone` per file. The
nesting was verified by reading and by clicking, and Pass 6 says so.

---

## Corrections to the previous handoff

1. **"56 commits ahead" is stale.** It is **58** at `5924dfe`. Measure it.
2. **Numbers have moved.** Web suite **180 → 182** (S9 adds two). API suite
   unchanged at **401** — S9 changed no Python. `tsc` **38** and `eslint` **543**
   both unmoved; `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` now compares 415 files / 173 guardrails / 101 edges**, not
   414 / 173 / 101. The fixture is committed and the tree is clean against it.
4. **Review record line map has moved.** Passes are now at `:58`, `:162`,
   `:299`, `:453`, `:566`, `:731`; the real `## Sign-off` heading is at **`:907`**.
   Trap 3 below still applies and the numbers in it are updated.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for five sessions; keep it that way.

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
  Postgres **5434**, Fuseki **3030**. With both up: **401 passed** (171s). Cold,
  it reads `182 passed, 8 failed, 50 errors`, every failure a `psycopg`
  connection refusal. That is *service down*, not *code broken*.
- **Web suite: 182 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S10's new test goes in `apps/web/lib/initiatives/`, which **does
  not exist yet** (`ls apps/web/lib/initiatives` → No such file or directory).
  One level deep, so creating it is enough; two would be silently uncollected.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S9 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `5924dfe`: `Unit (npm test) exit 0` (182 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`). **Clear `.next/dev/types` first** — trap 11.
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation.
- **Ruff: run it PINNED or it lies.** CI installs `ruff==0.15.20`
  (`ci-python-fastapi.yml:73`) and the workflow's own comment says why. Green at
  HEAD:
  ```bash
  uv run --with "ruff==0.15.20" -- ruff check .          # All checks passed!
  uv run --with "ruff==0.15.20" -- ruff format --check . # 163 files already formatted
  ```
  An **unpinned** `--with ruff` resolves 0.16.x and reports `Found 182 errors` /
  `6 files would be reformatted`. That is the ruff version, not the repo.
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** returning `{"status":"ok","fuseki":true,"postgres":"ok"}` — the web
  app's first fetch otherwise races uvicorn's boot and the screen shows "Could
  not load engagement" for a reason that is not a defect. Gap Analysis and
  Reality both took ~5s to leave "Computing gap analysis…" on a cold next dev;
  read the page again rather than calling it broken.
  Engagements with a custom stream: `eng-f27e122e`. Without: `eng-a774560a`.
- **Playwright cannot run here.** `ots-keycloak-1` is stopped and `sso-required`
  fails closed without Keycloak on 8081 (`apps/web/playwright.config.ts:11-13`).
  Do not claim an e2e run. S8 and S9 each moved a selector without running the
  spec, and both said so.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. Conventional Commit, always.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: once in the header prose at `:18-19`, which describes the
   convention, and once as the real heading (now `:907`). Splitting on
   `text.index("## Sign-off")` truncates the file and **silently deletes the
   earlier passes**. Split by line number, or on the last occurrence. S8 did
   this and had to `git checkout --` the record and redo it.
4. **Check the record with the gate, not by eye** — it catches both of the
   above. This is the invocation that works:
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
   The truncation in trap 3 shows up here as
   `["records no passes ('## Pass N — findings: K')"]`.
5. **`git checkout --` cannot restore a mutation to a NEW file.** An untracked
   file is not in the index, so a mutation test on the test file you just wrote
   is unrecoverable that way. Copy it to the scratchpad first and copy back.
6. **`kg check` regenerates on failure.** A bare diagnostic run dirties the
   tree. Run it, then commit `.agent-rfc/fixtures/knowledge_graph.json` if it
   moved. It moved in S8 and again in S9.
7. **Every changed gated path must be inside the design's scope globs.** S8's
   step 5 was refused on this and left undone. S10 has the same problem waiting
   in its step 4 — see § S10.
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**; `fnmatch` reads
   it as a character class and reports a false miss. Import the gate and use
   `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.** S8's
   mutation run showed the plan's allowlist for `initiative-card.tsx` matched
   neither banned literal; it was dropped rather than carried. Run the mutation
   that empties the allowlist — it tells you which entries are real.
10. **A positive `includes` assertion is weaker than it looks.** S9's first
    draft asserted the new button label was present — but the label and the
    dialog **title** are the same string, so renaming the button alone left the
    test green. Count the occurrences and subtract the title's, and run the
    mutation that renames only the control. `grep -c` your needle before you
    trust it.
11. **`tsc` reads 42, not 38, after a dev server has run.** `next dev`
    generates `apps/web/.next/dev/types/validator.ts` and `tsconfig.json`
    explicitly includes `.next/dev/types/**/*.ts`, so the ratchet step fails on
    four errors that are not yours. Prove it rather than assuming:
    `rm -rf apps/web/.next/dev/types` restores 38, and the sorted error sets
    with and without your slice are identical. `.next/` is gitignored
    (`apps/web/.gitignore:17`), so nothing dirties the tree.
12. **`pytest -k <name>` with no match exits 5, not 0 — and `-q` says so
    quietly.** Measured at `5924dfe`:
    `python -m pytest services/api/tests -k initiative_status -q` →
    `no tests collected (401 deselected)`, exit **5**. S10's plan tells you to
    run exactly that and "expect: all selected tests pass", which an empty
    selection satisfies vacuously. Read the collected count, not the word
    "passed".
13. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file.

---

## S10 · what the plan says, and what has moved under it

Read § S10 of the plan; it is authoritative on steps, tests and commit. Six
things to know first, all re-verified at `5924dfe` by opening the files.

- **Anchors are good except one range.** `initiative-card.tsx:165` is
  `{canEdit && initiative.status === "draft" ? (` — correct, and the
  Accept/Dismiss pair it gates is `:165-190`.
  `initiatives-workspace.tsx:285` is `onDismiss={(item) => void
  handleStatus(item, "dismissed")}` — correct. `handleStatus` is `:159-193`
  with its type at `:161` — correct. **But the success banner the plan sends you
  to is `:180-186`, not `:181-188`.** `:188` is the **error** banner in the
  `catch`; a `draft` branch added there lands on the failure path. Three other
  `setBanner` calls sit above at `:133`, `:142`, `:148` — not yours.
- **The API claim is true, and provably so for initiatives, not just options.**
  The plan cites `solutions_router.py:29` (`OPTION_STATUSES = {"draft",
  "accepted", "dismissed"}`), which is the *option* constant.
  `set_initiative_status` (`:231`) validates against that **same** set at
  `:237`, so `draft` is accepted for an initiative row today. That is the thing
  your API test pins. `set_option_status` is `:161`; there is no create and no
  update on that router, so manual authoring stays **PB-110**.
- **Two honesty defects on the restore path, both OUT of scope — note, do not
  fix.** `solutions_router.py` is **not** in the design's 17 globs. (a)
  `require_consultant`'s 403 message reads "Only consultants may accept or
  dismiss initiatives" — a restore is neither. (b) `record_audit` writes
  `action="initiative.draft"`, so the audit verb for a restore is a noun. Both
  are `ambiguous-signals` items for PB-061's own record, not for S10.
- **Step 4's sibling is NOT where the plan says it is, and its real home is out
  of scope.** `solution-option-card.tsx` has **no status gate** — it passes
  `status` and `canEdit` straight to `DraftActionCard` (`:70-76`), and the gate
  is `apps/web/components/shared/draft-action-card.tsx:64`
  (`canEdit && status === "draft"`). `components/shared/**` is **OUT** of the 17
  globs. The plan's own escape hatch covers this — "if it does not, say so in
  the review pass and leave it" — so **leave it and say so**, exactly as S8 did
  with `alignment_router.py`. Do not widen a glob; that has now been the wrong
  answer four times this week.
- **Two things about that shared card, for the record and not for S10.** Its
  docstring at `:23` says "Shared Accept/Dismiss card chrome for initiatives and
  solution options", but `grep -rn "DraftActionCard" apps/web` finds exactly one
  user — the option card. `initiative-card.tsx` carries its own copy of the same
  chrome. That is the `docs-match-behaviour` + `no-copy-paste` pair, unowned by
  any slice. And `:40` is `border-emerald-500/40`, which
  `lib/shell-type.test.ts:15`'s `HARDCODED_TW_HUES` would catch — the file is
  absent from that test's list. Do not "fix" that by adding it to the list in
  S10; it would go red and the file is out of scope.
- **`lib/shell-type.test.ts` asserts all three S10 files use semantic tokens.**
  `initiative-card.tsx`, `initiatives-workspace.tsx` and
  `solution-option-card.tsx` are all in the list at `:38-82`: no hex, no
  `oklch(`, no raw Tailwind hue in `bg-|text-|border-`. A dialog copied from a
  precedent must use `variant="destructive"` and `text-muted-foreground`, not
  `text-red-500`. This test will fire; it is not a new rule.

**PB-061's line number in the plan is wrong.** The plan says the owner decision
lives at `docs/PRODUCT_BACKLOG.md:443`. It does not. PB-061's **open row** is
`:114`; the owner decision "required category plus required free text" is item 4
at **`:464`** (`:439` is a different list's item 3, which only names the row).
PB-110's row at `:89` already records that S10 closes the reversible half and
says in terms: *do not duplicate PB-061's row*. So S10 updates **PB-061's `:114`
row** to say the confirmation landed and the mandatory reason did not, and
touches PB-110's row only if it needs re-dating. Do not close PB-061.

**Scope, checked with `pg._any(path, pg.design_scope(text))`:**

| Path | |
|---|---|
| `apps/web/components/initiatives/initiative-card.tsx` | **IN** |
| `apps/web/components/initiatives/initiatives-workspace.tsx` | **IN** |
| `apps/web/components/alignment/solution-option-card.tsx` | **IN** |
| `apps/web/lib/initiatives/status-transitions.test.ts` | **IN** |
| `services/api/tests/**` | **IN** |
| `apps/web/components/shared/draft-action-card.tsx` | **OUT** |
| `services/api/solutions_router.py` | **OUT** |
| `apps/web/components/ui/dialog.tsx` | **OUT** |

Read the three OUT files, import from them, do not edit them. If S10 turns out
to need an edit in any of them, **stop and say so before editing**.

**No e2e selector moves this time.** `grep -rn "Dismiss\|Accept" apps/web/e2e`
finds nothing on the initiatives screen — `demo-recording-flow.ts:205` clicks
"Draft initiatives with AI" and asserts the drafted-count banner, neither of
which S10 changes. Unlike S8 and S9, check and then say so rather than looking
for one.

**One lib test to keep in mind while editing `initiative-card.tsx`:**
`lib/alignment/score-vocabulary.test.ts` bans two built literals across `app/`
and `components/`, and allowlists exactly one file
(`components/initiatives/initiatives-workspace.tsx`). New prose on a restore
control must not reintroduce "Alignment score" or "alignment scores first".

**The manual check is not optional.** `npm test` has no DOM renderer, so every
assertion in S10 is a source-text assertion. S10 changes which controls appear
on a card at three different statuses, so
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
`matches-the-existing-component-language` are **none of them n/a**. Bring the
stack up, draft initiatives on `eng-a774560a`, then accept one and dismiss one
so all three statuses are on screen at once; confirm the dialog opens, that
Cancel writes nothing (check the API, not just the screen), and that a restore's
banner says *restored* and not *dismissed*. Write what you saw into Pass 7. If
the stack will not come up, **write that the controls were not clicked**.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside them needs its own record
   (`agentsmith design new <slug> --scope …`), as PB-116 and PB-117 did. Answer
   **every** pillar in the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, and
   run the mutations that prove each guard, each allowlist entry and each
   positive assertion is real (trap 10).
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S10 is Pass 7**, and the
   Sign-off becomes S4–S10. The record's standing obligation:
   `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
   `matches-the-existing-component-language` must be **declared** — checked with
   what you actually looked at, or n/a with the reason. Never ticked by
   implication. Name the `apps/web/node_modules/next/dist/docs/` guide you read
   (next@16.2.9), per `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — archive with date and evidence; dated close sentence; remove
   the open row. Check an id exists before citing it: F8 has **no** backlog row
   (`grep -n "F8" docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md`), which S8
   discovered the hard way for F7.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved. S10 adds a test file, so expect **416**.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

**On the trailer rule, corrected in `895b3f8` and repeated here because three
handoffs got it wrong.** `process_gate.py:417` is `def trailer(...)` and it
returns `found[-1]` — the **last** match. A second `Design:` trailer is not
refused; it is silently ignored, and the commit is graded against whichever one
is last. Likewise CI walks `rev-list --reverse --no-merges base..head` (`:1209`),
so a **merge commit is skipped, not rejected** — its changes ride in ungraded.
Both are still reasons to keep one slice per commit and not to merge, but neither
is a gate that stops you. Do not rely on being caught.

A docs-only follow-up (`docs/**`, `**.md`) is **not** gated and takes no
trailers; `cea162f` and `895b3f8` are the examples.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
2. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. Still there,
   seen again in S8's walk. No slice owns it. Mint an id only if you intend to
   fix it.
3. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5).
   Each scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no
   `tabIndex`, no `role`; `document.querySelectorAll('table a,table button').length`
   is **0**. Pre-existing, unfiled, owned by no slice. Same rule: mint an id only
   if you intend to fix it.
4. **`DraftActionCard`'s docstring over-claims and its `:40` hue is
   unasserted** (new, § S10 above). Out of every current slice's scope. Unowned.
5. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
6. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
7. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
8. **PB-109** carries S8's unlanded `_score_unit` docstring as a note. It stays
   **Open** and blocked on PB-108.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns recovery, and S9 did not touch it.** Do not change
  `_seed_from_tasks` (`services/api/process_model_router.py:720`, called at
  `:835` and `:865`). Its delete-before-write ordering is the F8 recovery gap;
  S9 made the trigger deliberate, which is the containment, and the Sign-off
  says so explicitly so it cannot be read as recovery.
- **PB-110 owns initiative authoring, and S10 must not start it.** S10 ships the
  reversible half only — a way back from `accepted`/`dismissed` plus a
  confirmation. No create, no edit, no reason field.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
