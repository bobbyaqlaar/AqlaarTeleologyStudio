---
status: active
scope:
  - services/api/tests/conftest.py
  - services/api/tests/test_fresh_database.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-137 — on an empty database, nine API tests run before anything creates the schema

## Problem

The API suite first ran on GitHub on 2026-12-20 (`8a9dd89`, CI: Python/FastAPI
run 50600489445): **482 passed, 11 failed**. Nine of the eleven fail with
`psycopg.errors.UndefinedTable: relation "audit_events" does not exist`:
`test_gap_reply_bounded.py` (6), `test_event_loop_db.py` (2),
`test_agent_schedules.py::test_run_due_persists_each_run_and_its_audit` (1).
(The other two are PB-138.)

**Reproduced locally** on an empty database: `CREATE DATABASE` in the local
Postgres container, the full suite pointed at it through `OTS_DATABASE_URL` —
**9 failed, 484 passed**, the same nine. On the long-lived local database they
pass, because its schema already exists.

The schema comes from `db.init_db()` (alembic `upgrade head`, then seed), which
the app runs once at startup in `main.lifespan`. The suite has no such step: 12
call sites in 7 test modules call `init_db()` themselves, and every other
DB-backed test depends on one of those having run earlier in the same session.
On an empty database, whether a test passes depends on file order.

## Approach

1. **`conftest.py`: one session-scoped, autouse fixture runs `db.init_db()`
   before the first test** — the app's own startup step, not a second path to
   the schema (`use-existing-apis`, `environment-parity`). Every DB-backed
   test then starts from what a started API would see.
2. **When Postgres is not reachable** (`sqlalchemy.exc.OperationalError`), the
   fixture does not abort the session: it emits a `pytest` warning naming the
   failure and continues, so the unit tests that need no database still run,
   and every DB-backed test still fails on its own `OperationalError` exactly
   as before — the documented cold-machine reading ("service down", not "code
   broken") is unchanged. Any other exception (a broken migration) is raised:
   that is a defect, not a missing service (`when-the-fallback-fails`).
2a. **When the credentials are missing** (no `.env`; `credentials.required`
   raises `RuntimeError` naming the variable): the fixture resolves the
   database URL **before** importing `db`, and on that error warns with the
   message (a variable name, never a value) and continues — the unit tests ran
   without a `.env` before this fixture and must still. Added after review
   (Pass 3): the first version imported `db` unguarded, and five unit tests
   errored at session start on a machine with no `.env`.
3. The 12 existing `init_db()` calls stay: idempotent, and each documents what
   its own module needs. Removing them is churn across 7 files for no
   behaviour change.
4. **Test, `test_fresh_database.py`** — the CI condition itself, as a
   contract: create a uniquely named empty database on the same server, run
   `pytest services/api/tests/test_gap_reply_bounded.py` in a subprocess
   against it, assert it exits 0, and drop the database in `finally`. Red
   before the fixture (that file is six of the nine), green after. Only its
   own `ots_fresh_<uuid>` database is ever dropped.

### Not done

- Per-test isolation (a transaction per test, or a database per module) — a
  larger change, and not what failed.

## Pillars

- P1 applies — this record precedes the code; each path is checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — no package added; `init_db` is the app's existing startup step; `sqlalchemy.engine.make_url` (installed) builds the scratch database's URL from the configured one.
- P3 n/a — no new execution path in the app; test infrastructure only.
- P4 applies — the new test is red before the fixture and green after, measured; every assertion and the fixture mutated (fixture removed; the `OperationalError` branch made to swallow everything); each confirmed by sha256 and restored.
- P7 applies — pytest fixtures; Pydantic and handlers untouched; ruff check and format.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — no untrusted content.
- P12 applies — the scratch database's URL is derived from `credentials.database_url()` (the environment) with only the database name replaced; no credential is written, logged or printed; the subprocess inherits the environment.
- P13 applies — no test is skipped or weakened; a Postgres outage still fails every DB-backed test; only an unreachable server is tolerated by the fixture, and it says so as a warning.
- P14 n/a — no fixture or baseline pinned to the old behaviour.
- P15 applies — the warning names "schema not created: Postgres unreachable", so a cold run cannot read as a migrated one.
- P16 applies — the fixture's only fallback is "continue without a schema" on `OperationalError`; any other failure raises and stops the session.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — the suite starts from the schema the app starts from, on CI's empty database and on a developer's old one.
- `use-existing-apis` — `init_db`, not a hand-rolled `create_all`.
- `test-the-contract` — the test reproduces CI's condition (an empty database) instead of asserting the fixture ran.
- `when-the-fallback-fails` — an unreachable server is tolerated and named; a broken migration is not.
- `run-the-gates-ci-lists` — found by the first CI run of the suite, reproduced locally before any change.
