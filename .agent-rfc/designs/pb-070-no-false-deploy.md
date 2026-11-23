---
status: active
scope:
  - .github/workflows/cd-production.yml
  - .github/workflows/cd-staging.yml
  - services/api/auth.py
  - services/api/main.py
  - services/api/tests/test_auth_mode_profile.py
---
# Stop the false deploy and refuse auth off outside dev

## Problem

`.github/workflows/cd-production.yml` runs after CI succeeds on `main` and calls `bobbyaqlaar/AgentSmith/.github/actions/deploy-placeholder@v3.0.0` when `DEPLOY_COMMAND` is unset. That step succeeds without deploying. `.github/workflows/cd-staging.yml` does the same, and its failure notice then says the smoke test failed. `services/api/auth.py` defaults `OTS_AUTH_MODE` to `off` when no issuer is set, and `main.py` starts with that mode under any `ENVIRONMENT`. An unset `ENVIRONMENT` is already treated as production by the tracing notes in `docs/OPERATIONS.md`.

## Approach

- Production and staging each refuse to call `deploy-placeholder` when `DEPLOY_COMMAND` is empty. The job fails and says the deploy is not wired. The rollback or smoke-failure notice runs only after a deploy step was attempted, so an unwired deploy is not described as a smoke failure.
- `refuse_auth_off_outside_dev()` reads the live mode. `off` is allowed only when `ENVIRONMENT` is `dev`, `development`, `local`, `test`, or `testing`. Unset, `staging`, and `production` raise `AuthModeRefused` before the process serves. `optional` and `required` are unchanged. The API lifespan calls this after `.env` is loaded. Startup still continues when Postgres or Fuseki is down. That remains PB-065. `/health` is unchanged and still reports ok without checking Postgres. That remains the later runbook item.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. The guard is a function in `auth.py`.
- P3 gap — PB-103. No new span.
- P4 applies — `test_auth_mode_profile.py` asserts the refusal and the allowed dev profiles.
- P7 applies — Existing FastAPI lifespan. No new model.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — `DEPLOY_COMMAND` stays a GitHub secret. The workflow prints only that it is unset.
- P13 applies — An empty deploy command fails the job. It does not become a successful deploy. Auth `off` outside a dev profile raises. It does not become a quiet demo actor.
- P14 n/a — No fixture re-pin.
- P15 applies — Job failure from an unwired deploy is named separately from a smoke failure. `/health` still saying ok is not claimed as a Postgres check.
- P16 applies — A refused mode fails process start. The operator sees the exception. There is no second mode that swallows it.

## Deviations

none

## Dependencies

none

## Levers

- `gate-integrity` — A green production job must not be a placeholder. An empty `DEPLOY_COMMAND` fails the job.
- `failure-mode-visibility` — The log says the deploy is not wired. The smoke notice does not run for that failure.
- `ambiguous-signals` — Unset `ENVIRONMENT` is not a dev profile. Auth `off` raises there.
- `channel-precedence` — `off` is the header and demo-actor channel. It is refused outside the named dev profiles.
