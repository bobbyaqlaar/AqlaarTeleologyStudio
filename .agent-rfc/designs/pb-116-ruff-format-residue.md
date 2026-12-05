---
status: active
scope:
  - services/api/alignment_router.py
  - services/api/engagements_router.py
  - services/api/stream_scope.py
---
# PB-116 · The ruff format residue that fails CI at the format step

Backlog row: **PB-116**, `docs/PRODUCT_BACKLOG.md`, filed 2026-12-05 while
landing plan S5. This design exists because that fix does **not** fit the
design it was found under.

## Problem

`.github/workflows/ci-python-fastapi.yml:88` runs `ruff format --check .` as a
blocking step. It has never run: until `88868ae` (plan S4) that workflow called
a missing `./.github/workflows/eval-ttft-live.yml`, and GitHub rejects such a
workflow whole, so every step in it — ruff, `kg check`, the RFC gate, the API
suite — was never executed on this `main`.

Run locally on `126db54` with the version CI pins (`ruff==0.15.20`, the pin at
`ci-python-fastapi.yml:73`):

```
$ ruff check .
All checks passed!
$ ruff format --check .
Would reformat: services/api/alignment_router.py
Would reformat: services/api/engagements_router.py
Would reformat: services/api/stream_scope.py
3 files would be reformatted, 160 files already formatted
```

So the first push of this `main` fails CI at the format step, in three files no
slice of
`docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` touches.

**Why this needs its own record.** All three files are **outside** the sixteen
scope globs of `.agent-rfc/designs/workshop-journey-remediation.md`, which names
`services/api/process_router.py`, `services/api/process_model_router.py` and
`services/api/tests/**` on the API side and nothing else. A reformat committed
under that design would be refused path by path, and widening a thirteen-defect
UI design to cover unrelated formatting would make its scope mean nothing.

## Approach

Run `ruff format` on exactly those three files with the pinned version, and
commit nothing else. Three hunks, all of them line-wrapping:

- `alignment_router.py:252-256` — a six-argument call joined onto one line.
- `engagements_router.py:973-977` — a list comprehension joined onto one line.
- `stream_scope.py:19-23` — a set comprehension split across four lines.

No identifier, literal, argument order, control-flow or import changes. Verified
by reading `ruff format --diff` before running it and by diffing the token
streams after: see `## Levers`.

Deliberately **not** done here:

- **No `ruff check --fix`.** `ruff check .` already passes; a lint fix would be a
  behaviour change wearing a formatting change's commit message.
- **No repository-wide `ruff format .`.** It would touch 160 files that are
  already formatted — a no-op in the best case and an out-of-scope diff in the
  worst. The three names come from `--check`'s own output.
- **No new test.** The guard already exists, is blocking, and is demonstrably
  able to fail: it fails at `126db54` and passes after this change. Adding a
  second assertion of the same property in `services/api/tests/` would be a
  duplicate of the gate, and that path is not in this scope.

## Pillars

- P1 applies — this record precedes the edit; scope is the three files
  `ruff format --check .` names, and the backlog row PB-116 states the evidence.
- P2 applies — searched first: `ruff check .` is green, so the only residue is
  formatting, and `ruff format --check` names the whole of it (3 files, 160
  already clean). The minimal change is those three files and nothing else. No
  dependency is added — `ruff==0.15.20` is already pinned by CI and is run
  through `uv run --with`, not installed into the project.
- P3 n/a — no command, route, job, hook or LLM call is added or moved; the three
  hunks are line-wrapping inside existing functions, so no execution path is new
  and no span changes.
- P4 applies — the failing-then-passing check is the gate itself:
  `ruff format --check .` exits 1 naming three files before, and exits 0 after.
  Mutation-checked by re-introducing a wrap in one of the three files and
  confirming `--check` names that file again, so the check is not passing
  because it stopped looking. The API suite (401 passed) is the regression
  guard that the reformat changed no behaviour.
- P7 applies — stack rules are untouched: no Pydantic model, async handler,
  type annotation or import is edited. `ruff format` is the formatter this
  stack's CI step already declares.
- P8 n/a — the change emits no telemetry and reads no endpoint variable.
- P9 n/a — no orchestration; no worker, queue or checkpointer is involved.
- P10 n/a — no LLM call, so no routing decision.
- P11 n/a — no untrusted content is read. The inputs are three files already in
  the repository, reformatted by a pinned tool.
- P12 n/a — no credential, secret or `.env` name is touched.
- P13 applies — nothing gets weaker: no check, threshold, exemption or allowlist
  is edited, no `# noqa`, no `# fmt: off`, no per-file ignore added to
  `pyproject.toml`. The opposite — a blocking gate that could not pass starts
  passing by fixing the code it judges, not by lowering it. The proven half is
  `ruff format --check .` exiting 0 locally on the pinned version; the declared
  gap is that GitHub has still executed nothing, because this `main` is unpushed
  (`git rev-list --count origin/main..HEAD` → 49 at `126db54`).
- P14 applies — one fixture moves: `.agent-rfc/fixtures/knowledge_graph.json`
  records a `last_modified` per `CodebaseFile`, so reformatting three tracked
  files re-pins those three timestamps. The projection each pins is "when this
  file last changed", and the symbol lists do not change, which is itself the
  check that the reformat moved no definitions. Rebuilt and committed in the
  same commit per `bash .githooks/process-gate kg check`.
- P15 applies — `ruff format --check .` has exactly two readings and they cannot
  be confused: a file list plus exit 1, or `N files already formatted` plus
  exit 0. The reading this design is worth guarding against is the third one —
  the step never ran at all, which is what produced this residue and which S4
  fixed. It is named in the backlog row and in `docs/review-levers.md` § Repo
  gates rather than left to be inferred from a green CI page.
- P16 applies — the recovery path if the reformat is wrong is `git revert` of a
  single commit that touches three files and no record but its own; the API
  suite is what says whether it was wrong. Nothing here is a fallback with a
  next rung to reach.

## Deviations

none

## Dependencies

none — `ruff==0.15.20` is already the version `ci-python-fastapi.yml:73` pins,
and it is run via `uv run --with "ruff==0.15.20"`, so nothing is added to
`services/api/requirements.txt` or `pyproject.toml`.

## Levers

- `gate-integrity` — the lever that found this. A blocking step that has never
  executed is not a gate; asking what `ci-python-fastapi.yml` would actually do,
  now that S4 made it loadable, is what surfaced three files CI will refuse.
- `run-the-gates-ci-lists` — the gates were run as CI lists them, with the
  version CI pins, against the state CI will see, rather than the ones
  remembered. `ruff check .` and `ruff format --check .` are separate steps
  (`:85` and `:88`) and only the second was red.
- `guards-must-be-able-to-fail` — the guard is shown failing before the fix and
  passing after, and then shown failing again on a deliberately re-wrapped line,
  so it is not passing by having stopped looking.
- `docs-match-behaviour` — `docs/review-levers.md` § Repo gates and the backlog
  row both said no row may be read as CI-green; this change removes one reason
  for that and the records say which reasons remain.
- `backlog-discipline` — PB-116 was filed open with its evidence when it was
  found, and is archived with the date and the commit when it closes, rather
  than being fixed silently in a slice that was about something else.
- `small-verified-slices` — three files, one commit, one design, no behaviour
  change, verified by the suite it could have broken.
- `no-redundant-artifacts` — no new test, no new config and no repository-wide
  reformat: the existing blocking step is the guard, and duplicating it in
  `services/api/tests/` would be a second copy of one property.
