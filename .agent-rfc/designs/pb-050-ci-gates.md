---
status: active
scope:
  - pyproject.toml
  - .github/workflows/ci-python-fastapi.yml
  - services/**
---
# Make the API CI gates grade this repository

## Problem

`ruff check .` and `ruff format --check .` fail on `main`. Thirty of the check failures are invalid syntax in `ReferenceDocs/Industries/Telecom-TMForum/get-pip.py`, a downloaded installer, not the application. The rest are import order after `load_dotenv` or a test `sys.path` insert, SQLAlchemy `== True` / `== False` filters, and a handful of unused or redefined names.

The guardrails job starts Postgres (`test` on port 5432) and sets `DATABASE_URL`. The API and its tests read `OTS_DATABASE_URL` and four suites open `postgresql://ots:ots@localhost:5434/postgres` themselves. Those tests never reach the service. The job also treats pytest exit 5 (no tests collected) as success. This repository has tests. Fuseki is not started, while the API defaults to `http://localhost:3030`.

The security job stays red. That is PB-101. This change does not edit the risk register or the agency manifest.

## Approach

- Ruff excludes `ReferenceDocs`. `services/api/main.py` ignores E402 because `load_dotenv` must run before the routers read the environment at import. Test modules that imported after inserting `services/api` on `sys.path` get that insert from `services/api/tests/conftest.py` instead, so the imports sit at the top. SQL filters use `.is_(True)` and `.is_(False)`. Unused and redefined names are removed. `ruff format` is applied to `services/`.
- `services/api/tests/postgres_url.py` is the only place a test builds a Postgres URL. With `OTS_TEST_ADMIN_URL` unset it stays on the local compose server. It does not follow `OTS_DATABASE_URL`, so a shell pointed at another database does not become the server where tests create databases.
- The workflow sets `OTS_DATABASE_URL` and `OTS_TEST_ADMIN_URL` to the Postgres service, starts Fuseki `5.1.0` (the compose image) and waits until `/$/ping` answers, and fails the job on every pytest non-zero exit, including 5.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. Ruff is already the CI lint.
- P3 gap — PB-103. No new span.
- P4 applies — `test_postgres_url.py` asserts the local default and the CI override. `pytest services/api/tests` is the suite the workflow runs.
- P7 applies — No new API model. SQL filters stay boolean column tests.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — CI uses the `test` role already written in this workflow and the Fuseki `admin` password already written in `docker-compose.yml`. Neither is a new credential.
- P13 applies — Exit 5 fails. An unset admin URL stays on local compose and does not inherit `OTS_DATABASE_URL`. Excluding `ReferenceDocs` does not exclude `services/`.
- P14 n/a — No golden fixture re-pin.
- P15 applies — `DATABASE_URL` is removed from the test step so a set-but-unread variable is not the database the tests use. PB-101 remains a failed security job, not a pass.
- P16 applies — The Fuseki wait exits 1 when ping never succeeds. Pytest's own exit code is the job's exit code.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — Tests create databases on the URL CI sets, and Fuseki is the same image compose runs.
- `run-the-gates-ci-lists` — `ruff check .`, `ruff format --check .`, and `pytest services/api/tests` are the steps this workflow runs.
- `gate-integrity` — No tests collected fails. The security pack is not edited to turn PB-101 green.
- `ambiguous-signals` — The test step no longer sets `DATABASE_URL`, which the suite does not read.
