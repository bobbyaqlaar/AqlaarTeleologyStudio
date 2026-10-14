# Review — no copy of AgentSmith (AgentSmith 3.0.0)

Design: `.agent-rfc/designs/agentsmith-3.md`. Owner request, 2026-10-15: move OTS onto 3.0.0. The
machine was re-installed at 3.0.0 first, with the owner's approval, so this repository's own gate judges
these commits.

Built in three commits:
- the framework sync `agentsmith sync` wrote (the launcher, `scaffold.json`), committed as it printed;
- the move onto the ports;
- the removal of the copy.

# Commit 2 — onto the ports

## Pass 1 — findings: 4

1. **CI's graph step asks the provider, and CI's job had none** (`implemented-not-invoked`).
   `process-gate kg check` asks the declared gate provider, and `ci-python-fastapi.yml` installed no
   `setup-agentsmith`, unlike CD. **Fix:** the setup step goes first in the job, after checkout and
   before its own setup-python, as the templates place it, so the provider's interpreter does not
   displace the job's 3.11.
2. **The design misdescribed the old CD smoke** (`docs-match-behaviour`). It said `run-evals.py`
   "skipped below three cases silently", then that it "could grade" the base cases. Read in the
   vendored copy: with no `actual_output`, it generated one with AgentSmith's own generic pipeline and
   judged that, a result its own warning calls "not meaningful". This repository has exactly three
   such cases. **Fix:** the design says so, and says the port's warning is the honest version: the
   floor never graded this application, and grades it once golden cases carry its outputs.
3. **The design called the seven fixtures "the security fixtures."** All seven are
   `fixtures/*_base.json`, AgentSmith's base datasets. **Fix:** corrected.
4. **The sync and the move in one commit would not pass review as written.** `agentsmith sync`
   prints its own commit, with `Review: n/a: framework sync 3.0.0`, which the gate accepts only while
   every file in the commit is one the framework wrote. **Fix:** the sync is its own commit, first;
   the move is this one.

## Pass 2 — findings: 0

Checked over the branch:
- **No workflow runs a copy.** No workflow names `./.github/actions/`, `scripts/` or `runtime.`, and
  none pins anything but `@v3.0.0`. Each of the five actions now referenced exists at the `v3.0.0` tag
  (read from GitHub), and every workflow and `providers.json` parse.
- **The new steps behave, run here through the 3.0.0 launcher:**
  - `kg check` passes with no graph committed, and says so;
  - `evals run --suite golden --fail-below 0.75` answers `not_gradable` and, as `providers.json`
    declares, warns and exits 0.
- **The rest:**
  - `rules check` finds 11 files current after the header re-render;
  - CD keeps its smoke step's environment, its failure handling and the Ops settings step last;
  - only the job's own setup-python and the by-path dependencies left it;
  - no file of the frozen core is touched;
  - the copy is still present after this commit, and nothing runs it.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — workflows and declarations
Group 2 · Quality / safety            [x] checked — `kg check` and `evals run --suite golden --fail-below 0.75` run in this checkout through the 3.0.0 launcher: a pass with no graph, a not_gradable warning as declared; each action referenced exists at v3.0.0
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere (@v3.0.0, ^3, 3.0.0); CD's Python setup and dependency install leave with the scripts they served
Group 4 · Process                     [x] checked — design before the change; the framework sync as its own commit; governance only, the frozen core untouched
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — an ungradable smoke warns and says why instead of scoring the framework's own generated output; a graded score below the floor still fails
Group 7 · Auth & session integrity    [x] checked — the same secrets passed by name; no secret committed; the composite actions come from the provider's tag

Tests added/updated:      none — the ports are held by AgentSmith's own tests and conformance at v3.0.0
Mutation-checked:          n/a here — AgentSmith's evals_contract, gate_contract_v3 and vendoring_retired suites
Gates run:                 rules check at 3.0.0 (11 current); kg check and the evals smoke run locally; every workflow and providers.json parse; every referenced action read at v3.0.0
```

# Commit 3 — the copy goes

## Pass 3 — findings: 0

- **What leaves:** 108 files. They are the 104 `verify_system --governed` names (`scripts/` 43,
  `runtime/` 50, `fixtures/` 7, `.github/actions/` 4) and the four leftovers the design names, so
  each directory leaves whole.
- **Nothing still refers to them**, read over the tracked tree after commit 2. No workflow, nor
  `pyproject.toml`, `docker-compose.yml`, `main.py`, `infra/`, `services/`, `apps/`, `.claude/` or the
  launcher, names them, outside comments and `process-gates.json`'s gated globs, which stay. No
  application file imports `runtime`.
- **After it, AgentSmith 3.0.0's `--governed` check finds no framework copy.** The five gaps it still
  names (`.cursor/hooks.json`, a committed graph, `docs/DESIGN.md`, `docs/REVIEW_LOG.md`, a
  `registry`) predate 3.0.0. The design leaves them out.
- **Lint is unchanged.** Ruff 0.15.20, the version CI pins, over this branch and over an export of
  `main` at `867dadd`:
  - `ruff check` finds the same 69 errors (37 in `services/`, 32 in `ReferenceDocs/`), none in the
    removed directories;
  - `ruff format --check` lists 53 files on the branch against 56 on `main`, three of them the copy.

  `main`'s CI already fails at that step (run 38303022611), so this branch's CI will too, before its
  graph step. That predates this change, sits in the frozen core and reference documents, and is the
  owner's.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — a deletion
Group 2 · Quality / safety            [x] checked — no tracked file refers to the removed paths; nothing imports them; ruff 0.15.20 finds the same 69 errors as on main, none in them
Group 3 · Architecture / hygiene      [x] checked — no copy of AgentSmith left (verify_system --governed, 3.0.0); the emptied paths stay gated
Group 4 · Process                     [x] checked — removed in a change of its own, as `agentsmith sync` advises, after the workflows stopped running it
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — main's lint failure is named, with its count, as this repository's and not this change's
Group 7 · Auth & session integrity    [x] n/a — no credential handling

Tests added/updated:      none — nothing tested here imported the copy
Mutation-checked:          n/a — a deletion
Gates run:                 verify_system --governed (3.0.0): no framework copy; ruff 0.15.20 check and format, compared with main; rules check (11 current)
```
