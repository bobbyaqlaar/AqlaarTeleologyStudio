# Review — pb-050-ci-gates

Design: `.agent-rfc/designs/pb-050-ci-gates.md`

**Files:** `pyproject.toml`, `.github/workflows/ci-python-fastapi.yml`, `services/**` (ruff format plus the test database helper)

## Pass 1 — findings: 0

- `environment-parity` — OK. `postgres_url.admin_url` stays on `localhost:5434` unless `OTS_TEST_ADMIN_URL` is set. The workflow sets that variable and `OTS_DATABASE_URL` to the Postgres service on port 5432. Fuseki is `stain/jena-fuseki:5.1.0`, the compose image, and the job waits for `/$/ping` before pytest.
- `run-the-gates-ci-lists` — OK. `ruff check .` and `ruff format --check .` pass. `pytest services/api/tests`: 199 passed, including `test_postgres_url.py`.
- `gate-integrity` — OK. Pytest exit 5 is no longer turned into success. `ReferenceDocs` is excluded and `services/` is still checked. SQL filters use `.is_(True)` and `.is_(False)`, not a Python `not` on the column. The risk register and the agency manifest are not in this change.
- `ambiguous-signals` — OK. The test step no longer sets `DATABASE_URL`. A set `OTS_DATABASE_URL` does not move the database the tests create; `test_unset_admin_url_is_local_compose` asserts that.
- `test-the-contract` — OK. The asserted values are the admin URL and the per-database SQLAlchemy URL.

The security job remains PB-101. This pass does not call it green. Local pytest used the compose database on port 5434. The GitHub-hosted Fuseki service was not started on this machine. The workflow fails that job if ping does not answer.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one URL helper
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked — exit 5 fails; DATABASE_URL is not the test database
Group 7 · Auth & session integrity    [x] n/a — no session change
```

Gates run: `ruff check .`, `ruff format --check .`, `pytest services/api/tests` (199 passed).

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in the six API files. The sign-off above is for this design's own work and is not repeated.

No E402, `sys.path` insert or hand-built Postgres URL was added; `test_handoff.py` relies on `conftest.py`. Ruff 0.15.20 check and format are clean. No workflow changed.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
