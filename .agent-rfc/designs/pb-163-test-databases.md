---
status: active
scope:
  - services/api/credentials.py
  - services/api/tests/**
  - apps/web/config/endpoints.json
  - apps/web/lib/config/endpoints.ts
  - apps/web/lib/config/endpoints.test.ts
  - apps/web/playwright.config.ts
  - apps/web/e2e/lib/drop-e2e-dataset.ts
  - apps/web/e2e/lib/drop-e2e-data.ts
  - .env.example
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/OPERATIONS.md
  - docs/SPECS.md
  - docs/review-levers.md
  - docs/manual-test-script.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-163 — the test suites write to databases of their own

## Problem

Both suites write to the developer's `ots` database. On 2026-12-28 it held 2,865
engagements, 2,820 of them certainly made by tests; the demo consultant's list took 8 s
or more (PB-162), and two browser tests had to stub it. The owner had the 2,820 deleted
and asked that the tests stop leaving them.

Deleting per test would touch 25 or so modules, miss every run that is killed, and still
leave people and audit entries behind. PB-155 already solved this for Fuseki: each suite
has its own dataset and drops it.

## Approach

1. **One helper, `services/api/tests/own_database.py`**: `recreate(name)`, `drop(name)`.
   Built on `postgres_url.admin_url`, which never follows `OTS_DATABASE_URL`. Both refuse
   any name that is not `ots_test_<pid>` or the browser suite's configured name, so a
   mistake cannot drop `ots`.
2. **API suite.** `conftest.py` assigns `OTS_DATABASE_URL` to `ots_test_<pid>` before any
   app module is imported, whatever the shell says. The schema fixture creates and
   migrates it, and drops it at the end together with those of runs that are no longer
   alive. Without credentials the variable is blanked: a DB-backed test then fails on the
   named missing credential and never falls through to a database the shell named.
3. **Browser suite.** `profiles.e2e.database` (`ots_e2e`) in `endpoints.json`. The first API
   server's command recreates it, so a killed run costs nothing; Playwright starts servers
   one after another, so the second finds it migrated. Global teardown drops it with the
   dataset. No Node Postgres client: teardown runs the same helper through `uv`.
4. **`OTS_DB_NAME`** overrides `services.postgres.database` when the URL is composed, as
   `FUSEKI_DATASET` does for the dataset. Without it the config would have to carry a URL
   with a password in it (PB-119). `OTS_DATABASE_URL` still wins; the config blanks it.
5. **The browser suite never adopts an API that is already running.** It did locally, and
   such an API writes to `ots`. Playwright now stops and names the port. The manual test
   script already says to stop it first.

Not here: PB-162 itself, and databases with random names left by killed runs of the ten
modules that make their own.

## Pillars

- P1 applies — design first; the owner asked for the outcome, this picks isolation over per-test deletes.
- P2 applies — no package. Reuses `postgres_url`, the PB-155 liveness rule and teardown.
- P3 n/a — test infrastructure; no traced operation.
- P4 applies — red first; each new assertion mutated; a child pytest run is given a decoy database and must leave it empty.
- P7 applies — type hints; no `any`.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 applies — database names are matched against a fixed pattern and quoted as identifiers.
- P12 applies — no credential in config or code; both are composed from the environment.
- P13 applies — no test weakened. `test_fresh_database` keeps its condition and gains two.
- P14 applies — knowledge graph rebuilt.
- P15 applies — "no credential", "Postgres unreachable" and "not dropped" are separate warnings.
- P16 applies — a killed API run is swept by the next; a killed browser run by the next recreate.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the name guard is in the helper that drops, not in its callers.
- `grep-for-siblings` — PB-155 gave the suites their own Fuseki dataset; Postgres is the sibling it left.
