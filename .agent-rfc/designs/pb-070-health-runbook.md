---
status: active
scope:
  - services/api/main.py
  - services/api/models.py
  - services/api/db.py
  - services/api/tests/test_health.py
---
# Report Postgres on /health, and say what the result means

## Problem

`GET /health` returns `status: ok` after a Fuseki ping and does not look at Postgres. Startup logs `postgres init failed` and keeps serving. That log is then easy to read as a healthy process. This deployment is one tenant. The operations guide does not say that, and it tells the operator to expect `{"status":"ok","fuseki":true}` with no Postgres result.

## Approach

- `postgres_state` runs `SELECT 1`. Success is `ok`. Any exception is `down`, and is logged. It does not migrate or seed.
- `/health` always runs that check and the Fuseki ping. `status` is `ok` only when Postgres is `ok` and Fuseki answered. Postgres `down` is HTTP 503 and `status` `down`. Postgres `not_measured`, or any other value, is HTTP 503 and `status` `not_measured`. Fuseki down with Postgres `ok` is HTTP 200 and `status` `degraded`, so the existing page can still read `fuseki: false`. None of those is `ok`.
- Startup still logs and continues. The comment says that log is not a healthy state.
- OPERATIONS §2.5 is the one-tenant runbook: one `tenant.yaml`, engagements are clients inside it, and the table of health results. The manual and the manual test script stop telling the operator that the old body means healthy.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. `SELECT 1` uses the existing engine.
- P3 gap — PB-103. No new span.
- P4 applies — `test_health.py` covers down, not measured, degraded, and ok.
- P7 applies — `HealthResponse` gains `postgres`. The route stays async. The check runs in a thread.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — The check does not print a URL or a password.
- P13 applies — `ok` requires both checks to have passed. A skipped Postgres value cannot become `ok`.
- P14 n/a — No fixture re-pin. The web still reads `fuseki` as a boolean.
- P15 applies — `ok`, `degraded`, `down`, and `not_measured` are different. A startup log is none of them.
- P16 applies — A failed `SELECT` is `down`, not an uncaught crash and not a skip. The process still starts. The next probe is `/health`.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — `ok` is both checks passed. `not_measured` is not `ok`. A startup warning is not a health result.
- `failure-mode-visibility` — Postgres down is HTTP 503 and a log line from the check.
- `gate-integrity` — The status function returns `not_measured` for a value it does not know.
- `guards-must-be-able-to-fail` — The down path and the not-measured path are tested.
