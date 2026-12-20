# Review — pb-137-schema-before-the-suite

Design: `.agent-rfc/designs/pb-137-schema-before-the-suite.md`

**Files:** `services/api/tests/conftest.py`,
`services/api/tests/test_fresh_database.py` (new), `docs/PRODUCT_ARCHIVE.md`,
`docs/BURNDOWN.md`, `docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))`; all
in scope. No application code and no web file changes.

## Measurements

| What | Reading |
|------|---------|
| CI run 50600489445 (`8a9dd89`), API step | 482 passed, **11 failed**; 9 with `relation "audit_events" does not exist` |
| Full suite on a new empty local database, before | **9 failed, 484 passed** — the same nine |
| `test_fresh_database.py` before the fixture | red: `test_gap_reply_bounded.py` on an empty database, `6 failed, 4 passed` |
| Full suite on a new empty local database, after | **495 passed**, 0 failed |
| `test_ci_workflow_refs.py` with `OTS_DATABASE_URL` at a closed port | 5 passed, warning `schema not created: Postgres unreachable (OperationalError)` |
| Scratch databases left behind (`pg_database` where `datname like 'ots_fresh_%'`) | 0, after every run including the mutations |

## Pass 1 — findings: 1

Scope: the whole diff, all seven groups.

1. **`guards-must-be-able-to-fail`.** The first version put the
   "tolerate only an unreachable server" decision inside the fixture, where
   no test could reach it: the design's P16 claim (a broken migration is
   raised) was declared, not enforced. Moved into `build_schema(init)`, which
   the fixture calls, and tested both ways
   (`test_only_an_unreachable_server_is_tolerated`); S2 and S3 below are the
   mutations that prove it.

**Mutations** — each confirmed by sha256 to change the file, run, and restored
to its original hash; all fired:

| Mutation | Fired |
|----------|-------|
| M1 demands the module fail on an empty database | `test_a_db_module_passes_on_an_empty_database` |
| M2 demands a summary pytest never prints | same |
| M3 demands a different warning | `test_only_an_unreachable_server_is_tolerated` |
| M4 demands a broken migration raise `ValueError` | same |
| S1 the fixture no longer builds the schema | `test_a_db_module_passes_on_an_empty_database` |
| S2 every failure tolerated (`except Exception`) | `test_only_an_unreachable_server_is_tolerated` |
| S3 an unreachable server tolerated silently | same |

## Pass 2 — findings: 0

Scope: the whole diff again. Checked: the scratch database's URL is built from
`credentials.database_url()` with only the name replaced, and nothing prints it
(the failure message carries pytest's own tail, not the URL); `DROP DATABASE`
names only the test's own `ots_fresh_<hex>`, in `finally`, `IF EXISTS`; the 12
existing `init_db()` calls are idempotent and still pass; `init_db` is the same
function `main.lifespan` runs. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the suite uses the app's one schema path (init_db); no second create_all.
Group 2 · Quality / safety            [x] checked — `when-the-fallback-fails`: only OperationalError is tolerated, named in a warning; anything else raises (tested). `environment-parity`: an empty database and a long-lived one now give the same reading. Secrets: none printed.
Group 3 · Architecture / hygiene      [x] checked — PB-137 opened and archived with evidence; levers' API row and the handoff carry the CI and fresh-database readings.
Group 4 · Process                     [x] checked — reproduced locally before any change; design first; test red first; staged by explicit path; one commit with both trailers; not pushed.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — `test-the-contract`: the test reproduces CI's empty database rather than asserting a fixture ran. 7 mutations, all fired.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change.

Tests added:           services/api/tests/test_fresh_database.py — two: a DB-backed module passes on a new empty database; only an unreachable server is tolerated when building the schema.
Mutation-checked:      yes — 7 (4 test-side, 3 source-side), all fired.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-20 on 8a9dd89 + this change.
                         API, empty database: 495 passed (9 failed before)
                         API, local database: 495 passed in 154.30s (493 before; +2)
                         ruff 0.15.20  check and format clean
                         bash .githooks/process-gate kg check: ✅ 452 files, 207 guardrails, 1,312 edges (451 / 205 / 1,311 before)
```

## Pass 3 — findings: 1

Scope: the whole change again, found while measuring PB-138 in a clean
worktree with no `.env`.

1. **`environment-parity` / a regression this row introduced.** With no
   `.env`, `services/api/tests/test_ci_workflow_refs.py` — five tests that need
   no database — read **5 errors**: the session fixture imported `db`, whose
   `database_url()` raises `RuntimeError` when `OTS_DB_USER` is unset, before
   any test ran. Before PB-137 those five passed. Fixed: `build_schema(resolve_url,
   init)` resolves the URL first and, on that error, warns with its message (a
   variable name) and returns; only then is `db` imported. Measured after, in a
   clean worktree with no `.env`: **5 passed**, warning `schema not created:
   OTS_DB_USER is not set…`. A broken migration still raises
   (`RuntimeError` from `init` is not caught: mutation S6).

Mutations, each confirmed by sha256 and restored; all fired:

| Mutation | Fired |
|----------|-------|
| M5 demands a different warning for missing credentials | `test_missing_credentials_leave_the_unit_tests_running` |
| S4 the URL no longer resolved first | same |
| S5 a missing credential aborts the session | same |
| S6 `RuntimeError` tolerated around `init` too | `test_only_an_unreachable_server_is_tolerated` |

## Pass 4 — findings: 0

Re-read the fixture, the three tests and the design. The warning carries the
`credentials.required` message, which names the variable and the template,
never a value. Nothing found.

Gates for this follow-up, 2026-12-20 on `2e37a12` + it:
`test_fresh_database.py` 3 passed; full API suite 495 passed in 155.21s (with PB-138's working change in the tree: its test file loses one parametrized case); ruff clean;
`kg check` ✅ 452 files, 207 guardrails, 1,312 edges.
