# Review — pb-070-health-runbook

Design: `.agent-rfc/designs/pb-070-health-runbook.md`

**Files:** `services/api/main.py`, `services/api/models.py`, `services/api/db.py`, `services/api/tests/test_health.py`

## Pass 1 — findings: 0

- `ambiguous-signals` — OK. `health_verdict` returns `ok` only for Postgres `ok` and Fuseki up. Postgres `down` is `down`. Any other Postgres value is `not_measured`. Fuseki down with Postgres `ok` is `degraded`. The lifespan comment says the startup log is not a healthy state. OPERATIONS §2.5 names each of those, and says a startup log is not a `/health` result.
- `failure-mode-visibility` — OK. A failed `SELECT 1` is logged and returned as `down`. The route sets HTTP 503. `curl -f` fails that response.
- `gate-integrity` — OK. An empty Postgres value cannot become `ok`. `postgres_state` returns `ok` only after `SELECT 1` succeeds. It does not migrate or seed on the probe.
- `guards-must-be-able-to-fail` — OK. The tests cover `ok`, `down`, `not_measured`, an unknown value, `degraded`, a raised `connect`, and the route with Postgres patched to `down`.

Startup still continues after a logged init failure. That remains PB-065. This slice does not call that log healthy. Fuseki down stays HTTP 200 `degraded` so a page can still read `fuseki: false`. That body is not `ok`.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one probe, one verdict
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package; the probe runs in a thread
Group 4 · Process                     [x] checked — PB-070 archived; PB-065 stays open
Group 5 · Intuitive UI                [x] checked — no screen change; `fuseki` stays a boolean
Group 6 · Signal integrity            [x] checked — ok, degraded, down, and not_measured are different
Group 7 · Auth & session integrity    [x] checked — /health stays unauthenticated; no role change
```

Gates run: `pytest services/api/tests` (220 passed). `ruff check` on the touched Python passed. No web files changed. GitHub has not run this main.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `main.py`. The sign-off above is for this design's own work and is not repeated.

One import and one `include_router`. `/health`, its states and the startup order are untouched.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
