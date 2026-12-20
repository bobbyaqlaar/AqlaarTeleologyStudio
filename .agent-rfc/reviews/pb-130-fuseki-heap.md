# Review — pb-130-fuseki-heap

Design: `.agent-rfc/designs/pb-130-fuseki-heap.md`

**Files:** `docker-compose.yml`, `.github/workflows/ci-python-fastapi.yml`,
`services/api/tests/test_ci_workflow_refs.py`, `.agent-rfc/measurements/pb-130/`
(new: harness and raw data), `docs/OPERATIONS.md`, `docs/PRODUCT_BACKLOG.md`,
`docs/BURNDOWN.md`, `docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))`; all
in scope. No application code changes.

## Measurements

The design's two tables (sizing at six ceilings; eight alternating pressure
runs) are the measurement; raw rows in
`.agent-rfc/measurements/pb-130/sizing.jsonl` and `pressure.jsonl`. After the
change, under the real compose file (no override):

| What | Reading |
|------|---------|
| Fuseki's running JVM flags | `-Xmx1g` |
| Full API suite against it | **496 passed** in 176.80s; Fuseki log: 0 `OutOfMemoryError` |
| Fuseki container memory after the suite | 580.5 MiB |
| Scratch datasets left on Fuseki | none (`/ots` only) |

## Pass 1 — findings: 3

Scope: the whole diff and the measurement process, all seven groups.

1. **`gate-integrity` — the obvious remedy was harmful.** Before measuring under
   pressure, 512m looked best (lowest memory, no errors loading thesauri). The
   alternating series showed 512m stalling Fuseki **18.5s and 19.2s** in two of
   three runs and Postgres to 3.8s. 1g was chosen on that evidence, and the
   floor is written into the compose comment, the test and OPERATIONS so it is
   not "optimised" back down.
2. **`ambiguous-signals` — what the cap proves.** None of today's runs
   reproduced PB-130's original severity, so "heap capped" must not read as
   "stall fixed". PB-130 moves to **In progress**, not archived; the e2e journey
   on this host is still unmeasured and the Docker VM allotment is the owner's.
3. **Harness defects of my own, found while measuring** (none in the
   committed result): the sampler missed its stop signal and held a pipe open
   (one run hung, its result was already written; fixed with `wait`); a series
   was edited while a script was running and was stopped and rerun from scratch;
   the 192m run crashed before deleting its scratch dataset, which was deleted
   after Fuseki was recreated. The saved harness has these fixed and is
   ruff-clean (the repo's `ruff check .` covers `.agent-rfc/`), with
   machine paths removed.

**Mutations** — each confirmed by sha256 and restored; all fired:

| Mutation | Fired |
|----------|-------|
| M1 demands a 2048m floor | `test_fuseki_runs_the_same_bounded_heap_locally_and_in_ci` |
| M2 demands compose and CI differ | same |
| S1 compose `-Xmx2g`, CI `-Xmx1g` | same |
| S2 CI drops `JVM_ARGS` | same |
| S3 both `-Xmx192m` (below the floor) | same |
| S4 compose sets `JVM_ARGS` on the `api` service, not `fuseki` | same |

## Pass 2 — findings: 1

1. **`no-hardcoded-endpoints` (PB-118's rule), found by a post-commit leak
   check.** A grep of the committed harness for credentials matched one line —
   the Postgres connection string, which holds only the variable **names**
   `OTS_DB_USER` / `OTS_DB_PASSWORD`, no value — but it showed the harness
   hard-coding `localhost:5434` and `localhost:3030` in four places. The
   harness now reads Fuseki's URL and dataset and Postgres' host, port and
   database from `apps/web/config/endpoints.json`, as the app does; the shell
   scripts take the ping URL from the same place. No literal endpoint remains
   (`grep -rnE 'localhost|3030|5434'` is empty); `kit.py state` and the ping
   still answer. The local commit was amended (it was never pushed).

## Pass 3 — findings: 0

Scope: the whole diff again. The test was red before the edits ("docker-compose.yml
sets no JVM_ARGS for fuseki"). `docker compose config` resolves the value. The
harness reads credentials from `.env` by name and prints none; no record holds
a credential or a machine path. OPERATIONS § 2.4a states the measured numbers
and leaves the VM size to the owner. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one value in two files by necessity (compose, CI); the test parses both.
Group 2 · Quality / safety            [x] checked — `environment-parity`: CI's Fuseki gets the developer's heap. The OOM floor is measured and documented where the value is set.
Group 3 · Architecture / hygiene      [x] checked — `docs-match-behaviour`: OPERATIONS § 2.4a. `minimal-host-dependency`: the VM allotment is a Docker Desktop setting, left to the owner with numbers. PB-130 status updated, not archived.
Group 4 · Process                     [x] checked — measured before choosing; design before edits; test red first; harness kept in the repo; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — the record says what the cap does not prove; 6 mutations, all fired.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change.

Tests added:           services/api/tests/test_ci_workflow_refs.py::test_fuseki_runs_the_same_bounded_heap_locally_and_in_ci
Mutation-checked:      yes — 6 (2 test-side, 4 source-side), all fired.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-20 on 8fd1580 + this change, Fuseki recreated from compose at -Xmx1g.
                         API  full suite: 496 passed in 176.80s
                         ruff 0.15.20  check: All checks passed!   format --check: 182 files already formatted
                         bash .githooks/process-gate kg check: ✅ 452 files, 211 guardrails, 1,312 edges (452 / 209 / 1,312 before)
                         Not run: the e2e journey (PB-130's own symptom) — the open part of this row.
```
