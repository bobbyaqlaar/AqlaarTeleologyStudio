# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-06
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `3b962aa` —
`fix: call the coverage total capture completeness` (S8).
**Remote:** local `main` is **56 commits ahead** of `origin/main` (`2a84204`)
as of `cea162f`, and this file makes 57. **Do not push unless asked.** Measure
the count, never copy it: `git rev-list --count origin/main..HEAD`.

**Next slice: S9** — confirm before replacing steps or removing one.
`docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` § S9.
The design and review records that unlock it are committed; **S9 adds Pass 6**.

This replaces the 2026-12-05 (`59ed6e6`) handoff wholesale.

---

## What landed since `59ed6e6`

| Commit | Slice | What |
|---|---|---|
| `3b962aa` | **S8** | F7: the headline score is a capture-coverage total, not a verdict. `reality-workspace.tsx:264` and the `alignment-heatmap.tsx:88` column header now read **"Capture completeness"**; `alignment-workspace.tsx:288`'s ranking sentence says the score is capture completeness, not a purpose verdict; `alignment-detail-panel.tsx` states it above the six bars; the e2e selector moved in the same commit. New `apps/web/lib/alignment/score-vocabulary.test.ts` |
| `cea162f` | — | Docs only. The one step of S8 that did **not** land is written onto PB-109's backlog row, with the reason |

**S8 did not do everything the plan's § S8 lists.** Its **step 5** — a docstring
on `_score_unit` in `services/api/alignment_router.py` — was refused on scope:
the file is gated (`services/**`) and is **outside** this design's globs. Do not
pick it up in S9. It is declared under `Not done, declared` in the review's
Sign-off and carried on PB-109's row; it belongs to PB-109's own design record.

**Also corrected by S8:** the design declares **17** scope globs, not the
sixteen the review record's header and two previous handoffs say. Count them:
`len(pg.design_scope(text))`.

---

## Corrections to the previous handoff

1. **"54 commits ahead" is stale.** It was 54 at `59ed6e6`; it is **56** at
   `cea162f`. Measure it.
2. **Numbers have moved again.** Web suite **179 → 180** (S8 adds one). API
   suite unchanged at **401** — S8 changed no Python. `tsc` **38** and `eslint`
   **543** both unmoved; `apps/web/ci-baseline.json` was **not** touched.
3. **`kg check` now compares 414 files / 173 guardrails / 101 edges**, not
   412 / 166. The fixture is committed and the tree is clean against it.
4. **The grep in § S8 of the plan is wrong and stays wrong.** Its
   "expect: no output" cannot hold while the same plan allowlists
   `initiatives-workspace.tsx:213`, whose prose contains the substring. After
   S8, `grep -rn "Alignment score" apps/web --include="*.tsx" --include="*.ts"`
   returns **one** hit, that one. Expect it; it is not a regression.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for four sessions; keep it that way.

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
  Postgres **5434**, Fuseki **3030**. With both up: **401 passed** (111s). Cold,
  it reads `182 passed, 8 failed, 50 errors`, every failure a `psycopg`
  connection refusal. That is *service down*, not *code broken*.
- **Web suite: 180 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**. S9's new test goes in `apps/web/lib/process/`, which already
  holds four test files, so it is picked up.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S8 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  At `cea162f`: `Unit (npm test) exit 0` (180 pass), `Type errors do not
  increase exit 0` (`38 / 38`), `Lint errors do not increase exit 0`
  (`543 / 543`).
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
  Do not claim an e2e run. S8 moved a selector in
  `e2e/reality-scoped-edit.spec.ts:59` without running the spec, and said so.
- Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** Nothing is
  pushed. No row anywhere may be called CI-green.

---

## Traps this session hit, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. Conventional Commit, always.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all.
3. **Do not split the review record on the FIRST `## Sign-off`.** The string
   occurs twice: once in the header prose at `:18-19`, which describes the
   convention, and once as the real heading (now `:731`). Splitting on
   `text.index("## Sign-off")` truncates the file to 259 lines and **silently
   deletes Passes 1–4**. Split by line number, or on the last occurrence. S8 did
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
   moved. It moved in S8.
7. **Every changed gated path must be inside the design's scope globs.** S8's
   step 5 was refused on this and left undone — the third time this week the
   right answer was a separate record, not a wider glob.
8. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**; `fnmatch` reads
   it as a character class and reports a false miss. Import the gate and use
   `pg._any(path, pg.design_scope(text))`.
9. **An allowlist entry that can never match is a lie, not insurance.** S8's
   mutation run showed the plan's allowlist for `initiative-card.tsx` matched
   neither banned literal; it was dropped rather than carried. Run the mutation
   that empties the allowlist — it tells you which entries are real.
10. **A sweep that reads `lib/` reads its own test file.** Build the needle at
    runtime rather than exempting the file.

---

## S9 · what the plan says, and what has moved under it

Read § S9 of the plan; it is authoritative on steps, tests and commit. Four
things to know first, all re-verified at `cea162f` by opening the files.

- **Anchors are good, with one drift.** `process-workspace.tsx:595` is the
  `Refresh steps from diagram` label, inside the `Button` the plan places at
  `:562-596` — correct, and `seedFromProcess` is called at `:573`.
  `process-model-workspace.tsx:447-451` is the per-step `Trash2`, with
  `deleteStep` at `:449` and `aria-label="Remove step"` at `:450` — correct.
  `vertical-process-matrix.tsx:529-571` is exactly the "Remove custom process?"
  dialog — correct. The plan's `enterprise-functions-directory.tsx:205-242`
  opens one line earlier, at **`:204`** ("Delete unused enterprise function?").
- **A THIRD destructive control the plan does not name, in a file S9 edits.**
  `process-model-workspace.tsx:879` is a `Trash2` button,
  `aria-label="Remove global"`, `onClick={() => onRemove(g.id)}`, no dialog;
  `onRemove` is wired at `:638` to
  `processModelService.deleteGlobal(engagementId, streamType, id)`. The plan's
  own test is named `every destructive process control is behind a confirm
  dialog`, and that name is **false** while this one is bare. Guard it too, or
  rename the test to the two controls it actually covers — do not ship both.
  This is the S7 pattern (`grep-for-siblings`): the sweep finds the sibling the
  plan missed. It is in scope.
- **The house pattern is NOT `DialogTrigger`.** Both precedents the plan sends
  you to use a controlled dialog — `pendingDelete` / `pendingDeleteCustom`
  state, then `<Dialog open={pending !== null} onOpenChange={…}>` with the
  trigger button elsewhere in the tree. `DialogTrigger` is exported by
  `components/ui/dialog.tsx` but used by exactly one file in the whole app,
  `components/engagements/create-engagement-dialog.tsx`, and that is a create,
  not a destroy (`grep -rln "DialogTrigger" apps/web/components apps/web/app`).
  So the plan's test sketch — "a `Button` that is not inside a
  `DialogTrigger`/`Dialog` block" — asks you to assert a nesting this codebase
  does not use. Write the weaker assertion the plan itself offers as the
  fallback, and **say in Pass 6 that the nesting was verified by reading**.
- **Neither S9 file imports `Dialog` today.** `grep -n "Dialog"` over
  `process-workspace.tsx` and `process-model-workspace.tsx` returns nothing, so
  the slice adds the import block. Copy it from one of the two precedents.

**Scope, checked with `pg._any`:** `process/process-workspace.tsx`,
`process-model/process-model-workspace.tsx`, `lib/process/destructive-controls.test.ts`
and `services/api/process_model_router.py` are all **IN**.
`components/scope/vertical-process-matrix.tsx`,
`components/scope/enterprise-functions-directory.tsx` and
`components/ui/dialog.tsx` are **OUT** — read them, import from them, do not
edit them. If S9 turns out to need an edit in any of the three, stop and say so.

**The manual check is not optional and the plan says so.** `npm test` has no DOM
renderer. Bring the stack up, open a stream's process screen, click both (three)
controls, confirm each opens a dialog and that Cancel writes nothing, and write
the result into Pass 6. If the stack will not come up, **write that the controls
were not clicked** — an unclicked screen marked `checked` is the F12 defect
itself.

`grep -rn "Refresh steps from diagram" apps/web --include="*.tsx"` returns
**one** hit today, `process-workspace.tsx:595`. After S9 it should return none —
unlike S8's grep, this one is satisfiable as written.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md` and its **17** globs.
   Anything outside them needs its own record
   (`agentsmith design new <slug> --scope …`), as PB-116 and PB-117 did. Answer
   **every** pillar in the form the gate parses: `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first, and
   run the mutations that prove each guard and each allowlist entry is real.
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S9 is Pass 6**, and the
   Sign-off becomes S4–S9. The record's standing obligation:
   `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
   `matches-the-existing-component-language` must be **declared** — checked with
   what you actually looked at, or n/a with the reason. Never ticked by
   implication. S9 adds two dialogs and renames a button, so **none of the three
   is n/a**. Name the `apps/web/node_modules/next/dist/docs/` guide you read
   (next@16.2.9), per `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — archive with date and evidence; dated close sentence; remove
   the open row. F8 has **no backlog row** (`grep -n "F8" docs/PRODUCT_BACKLOG.md
   docs/PRODUCT_ARCHIVE.md`); check before inventing one, as S8 did for F7.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

**Correction to three previous handoffs on the trailer rule.** They say "a
commit carries exactly one `Design:` trailer (`process_gate.py:417`)". That line
is `def trailer(...)`, and it returns `found[-1]` — the **last** match. A second
`Design:` trailer is therefore not refused; it is silently ignored, and the
commit is graded against whichever one is last. Likewise CI walks
`rev-list --reverse --no-merges base..head` (`:1209`), so a **merge commit is
skipped, not rejected** — its changes ride in ungraded. Both are still reasons
to keep one slice per commit and not to merge, but neither is a gate that stops
you. Do not rely on being caught.

A docs-only follow-up (`docs/**`, `**.md`) is **not** gated and takes no
trailers; `cea162f` is the example.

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
3. **The alignment heatmap's rows are not keyboard-reachable** (Pass 5, new).
   Each scope row is a `<tr>` with `cursor-pointer` and an `onClick`, no
   `tabIndex`, no `role`; `document.querySelectorAll('table a,table button').length`
   is **0**. Pre-existing, unfiled, owned by no slice. Same rule: mint an id only
   if you intend to fix it. Note it is the same *family* of defect S9 is about —
   if S9's thinking naturally covers it, say so rather than widening S9.
4. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
5. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
6. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.
7. **PB-109** now carries S8's unlanded docstring as a note. It stays **Open**
   and blocked on PB-108.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- **PB-111 owns recovery, not S9.** Do not change `_seed_from_tasks`
  (`services/api/process_model_router.py:720`, called at `:835` and `:865`). Its
  delete-before-write ordering is the F8 recovery gap; S9 makes the trigger
  deliberate, which is the containment.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
