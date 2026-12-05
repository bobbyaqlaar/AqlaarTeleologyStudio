# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-05
**Branch:** `main`
**HEAD:** this handoff's own commit. The last **code** commit is `5f0f8a0` —
`fix: look up a stream label safely, and stop blaming the API`.
**Remote:** local `main` is **54 commits ahead** of `origin/main` (`2a84204`),
this file included. **Do not push unless asked.** Measure the count, never copy
it: `git rev-list --count origin/main..HEAD`.

**Next slice: S8** — name the headline score what it measures.
`docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` § S8.
The design and review records that unlock it are committed; S8 adds **Pass 5**.

This replaces the 2026-12-05 (`ebe10d9`) handoff wholesale.

---

## What landed since `ebe10d9`

Six commits, each one slice, each with both trailers.

| Commit | Slice | What |
|---|---|---|
| `88868ae` | **S4** | Removed the `eval-ttft-live` job calling a workflow this repo does not have. `ci-python-fastapi.yml` had been rejected whole by GitHub, so ruff, `kg check`, the RFC gate and the API suite had never run. Added `services/api/tests/test_ci_workflow_refs.py` |
| `126db54` | **S5** | `.github/workflows/ci-web.yml`: `npm test` blocking, plus a tsc/eslint **ratchet** against the new `apps/web/ci-baseline.json`. Three steps tagged `# agentsmith:gate`. Web CI row added to `docs/review-levers.md` |
| `78df674` | **PB-116** | `ruff format --check .` was red in three API files — the first thing CI would have failed on. Own design record |
| `e8b7f77` | **S6** | F1: `Present` in the header, "Compare against the loaded baseline" on Gap Analysis, orphaned `objectives-context-panel.tsx` **deleted**. Four tests in `lib/nav-truth.test.ts` |
| `c43b0b3` | **S7** | F10: the review route passed no function directory, so the header showed the **standard library's** size as the client's count (11 vs 10). Fixed there **and** in `streams/[streamId]/page.tsx`, a second offender the new sibling test found |
| `5f0f8a0` | **PB-117** | The sign-off screen crashed on an engagement with a custom stream, and the error boundary blamed the API. Own design record |

**Do not re-open or re-credit:** PB-116 and PB-117 are closed and in
`docs/PRODUCT_ARCHIVE.md`. PB-113 is still **open** and owns the residue.

---

## Corrections to the previous handoff

1. **"44 commits ahead" was wrong.** That was the count at `cc6f513`, three
   commits earlier. Measure it, never copy it:
   `git rev-list --count origin/main..HEAD`.
2. **The frontend gate is no longer a gap.** `.github/workflows/ci-web.yml`
   exists (S5). `docs/review-levers.md` § Repo gates has a **Web CI** row, and
   its CI row no longer says `eval-ttft-live.yml` is called.
3. **Numbers have moved.** Web suite **168 → 179**. API suite **397 → 401**.
   `tsc` **45 → 38** (PB-117 cleared all seven TS7053). `ci-baseline.json` is
   `{"tsc_errors": 38, "eslint_errors": 543}`.
4. **`.github/workflows/` holds nine files**, not eight.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # owner-only, P1 is literal TODO — leave it
```

Nothing else. Both have been left untouched for three sessions; keep it that way.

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
  Postgres **5434**, Fuseki **3030**. With both up: **401 passed**. Cold, it reads
  `182 passed, 8 failed, 50 errors`, every failure a `psycopg` connection
  refusal. That is *service down*, not *code broken*.
- **Web suite: 179 pass, 0 fail.** `tsx --test lib/**/*.test.ts lib/*.test.ts` —
  `sh` expands `**` one level, so `lib/<dir>/x.test.ts` runs and anything deeper
  does **not**.
- **Run the three ci-web gates as CI will** — extract them from the workflow
  rather than retyping, which is how S5–S7 were checked:
  ```bash
  python3 -c "
  import pathlib,subprocess,yaml
  r=pathlib.Path('.'); d=yaml.safe_load((r/'.github/workflows/ci-web.yml').read_text())
  for s in d['jobs']['web']['steps']:
      if 'run' in s and s['name']!='Install dependencies':
          p=subprocess.run(['bash','-eo','pipefail','-c',s['run']],cwd=r/'apps/web',capture_output=True,text=True)
          print(s['name'],'exit',p.returncode)"
  ```
  Expected: `Unit (npm test) exit 0`, `Type errors do not increase exit 0`
  (`38 / 38`), `Lint errors do not increase exit 0` (`543 / 543`).
- **The ratchet may only fall.** If your slice lowers a count, lower
  `apps/web/ci-baseline.json` in the same commit. Raising it needs an
  owner-approved deviation.
- **Dev servers**, when you need to look at a screen: `.claude/launch.json` has
  `api` (port 8000) and `web` (port 3001). Start **api first and wait for
  `/health`** — the web app's first fetch otherwise races uvicorn's boot and the
  screen shows "Could not load engagement" for a reason that is not a defect.
  Engagements with a custom stream: `eng-f27e122e`. Without: `eng-a774560a`.
- **Playwright cannot run here.** `ots-keycloak-1` is stopped and `sso-required`
  fails closed without Keycloak on 8081 (`apps/web/playwright.config.ts:11-13`).
  Do not claim an e2e run.
- Ruff pinned `0.15.20`; `ruff check .` and `ruff format --check .` are both
  green at HEAD. Alembic head `s130a3b4c5d6`.
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Local
  `rules check` exits 1 against that mismatch — expected, not a defect.
- **GitHub Actions has still executed nothing on this `main`.** S4 removed the
  reason the API workflow could not load and S5 added the web job, but nothing
  is pushed. No row anywhere may be called CI-green.

---

## Traps this session hit, in the order they bite

1. **Commit subject ≤ 72 characters after the type.** The gate refuses longer
   ones outright. Conventional Commit, always.
2. **`## Pass N — findings: K` takes the count and nothing else.**
   `process_gate.py:373` anchors the heading; a suffix makes it parse as no pass
   at all. Check with the gate, not by eye:
   ```python
   import process_gate as pg  # from ~/.agent-framework/scripts
   pg.check_review(text, registry, adopted=config.registry_declared)
   ```
3. **`kg check` regenerates on failure.** A bare diagnostic run dirties the
   tree. Run it, then commit `.agent-rfc/fixtures/knowledge_graph.json` if it
   moved.
4. **Every changed gated path must be inside the design's scope globs.** S5
   needed `apps/web/ci-baseline.json` added to the design; S7's fix found a
   second route; PB-117's design grew twice as the change found its edges.
5. **Do not check scope with Python's `fnmatch`.** The gate's own `glob_match`
   escapes everything but `*` and `?`, so `[id]` is **literal**; `fnmatch` reads
   it as a character class and reports a false miss. Import the gate and use
   `pg._any(path, pg.design_scope(text))`.
6. **`|| true` in a workflow** trips the swallowed-failure sweep in
   `test_ci_workflow_refs.py`. Use `|| var=0` and validate the value instead.
7. **A sweep that reads `lib/` reads its own test file.** Build the needle at
   runtime rather than exempting the file — a guard exempting itself is the
   lever's own example.

---

## S8 · what the plan says, and what has moved under it

Read § S8 of the plan; it is authoritative. Two things to know first:

- **One line number drifted, because S6 moved it.**
  `alignment-workspace.tsx` — the plan says `:285-286`; the paragraph is now at
  **`:288`**, wrapped in a `flex-col sm:flex-row` row that also holds S6's
  "Compare against the loaded baseline" link. **Keep that row and that link**
  when you replace the sentence.
- Every other anchor is where the plan says, re-verified at `5f0f8a0`:
  `reality-workspace.tsx:264`, `alignment-heatmap.tsx:88` (`Gap score`),
  `alignment-detail-panel.tsx:26` (`BREAKDOWN_ROWS`),
  `services/api/alignment_router.py:122` (`_score_unit`),
  `e2e/reality-scoped-edit.spec.ts:59`.

`grep -rn "Alignment score\|alignment scores first" apps/web --include="*.tsx" --include="*.ts"`
returns **five** hits today: the two S8 renames
(`alignment-workspace.tsx:288`, `reality-workspace.tsx:264`), the e2e selector,
and two in `initiatives-workspace.tsx` (`:213`, `:261`) that describe where a
draft came from. The S8 test's allowlist also names
`initiatives-workspace.tsx:137,144` and `initiative-card.tsx:39` — all three
exist and say "alignment scores" in lowercase prose. `lib/alignment/gap-priority.ts:3`
is a **`.ts`**, so a `.tsx`-only walk never sees it; allowlisting it is
harmless but unnecessary.

The new test's `≥100 files` assertion has room: `find apps/web/app apps/web/components -name "*.tsx"`
is **117** today.

---

## How to land a slice

1. **Design** — S4–S15 are covered by
   `.agent-rfc/designs/workshop-journey-remediation.md`. Anything outside its
   sixteen globs needs its own record (`agentsmith design new <slug> --scope …`),
   as PB-116 and PB-117 did. Answer **every** pillar in the form the gate parses:
   `- P<n> applies|n/a|gap — <why>`.
2. **Tests that can fail**, then the implementation. Show them red first.
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit**,
   and rewrite `## Sign-off` to the cumulative state. **S8 is Pass 5.** The
   record's standing obligation: `keyboard-and-screen-reader-operable`,
   `works-at-real-viewport-sizes` and `matches-the-existing-component-language`
   must be **declared** — checked with what you actually looked at, or n/a with
   the reason. Never ticked by implication. Name the
   `apps/web/node_modules/next/dist/docs/` guide you read (next@16.2.9), per
   `apps/web/AGENTS.md`, or say why none was needed.
4. **Backlog** — archive with date and evidence; dated close sentence; remove
   the open row.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit the
   fixture if it moved.
6. **One commit**, conventional subject ≤72 after the type, with:
   ```
   Design: .agent-rfc/designs/workshop-journey-remediation.md
   Review: .agent-rfc/reviews/workshop-journey-remediation.md
   ```

A commit carries exactly **one** `Design:` trailer (`process_gate.py:417`), so
never batch slices and never merge — a merge commit cannot satisfy this gate.

Gated globs: `.agenticframework/process-gates.json`. **Not** gated: `**.md`,
`.agent-rfc/**`, `docs/**`, `data/**`.

---

## Open, and owner-only

1. **PB-113** — 38 tsc errors and 543 eslint errors remain, ratcheted not zeroed.
2. **A breadcrumb defect, noticed and deliberately unfiled** (Pass 3): on Gap
   Analysis the trail reads `Engagements › Zeta › Scope & Directory › Target
   State` while the heading and stepper both say **Gap Analysis**. No slice owns
   it. Mint an id only if you intend to fix it.
3. **PB-114** needs an owner decision; four of its five invariants are
   AgentSmith-side and paused by the 2026-09-17 decision at
   `governance-enforcement-tenant.md:20`.
4. **T-D1** in `governance-enforcement-tenant.md` has no approval id. Owner runs
   `agentsmith approve` at a terminal. An agent shell cannot.
5. **`agentsmith-2-0-upgrade.md`** — untracked, P1 is literal `TODO`. Leave it.

## Hard product constraints (unchanged)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Do not "fix" the stream tabs.
- **PB-082** — do not flip packs to published. **PB-107** — missing `tenant.id`
  returns `None`; do not make it raise.
- Unset `ENVIRONMENT` is production for redaction. Production workers:
  Temporal/Celery only. Seed only on a fresh DB (`eng-acme-001`).
- **Do not build:** PB-105, PB-082, PB-043, PB-001.
  **Do not close until actually fixed:** PB-052, PB-065, PB-107, PB-043,
  PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.
