# Review — pb-070-no-false-deploy

Design: `.agent-rfc/designs/pb-070-no-false-deploy.md`

**Files:** `.github/workflows/cd-production.yml`, `.github/workflows/cd-staging.yml`, `services/api/auth.py`, `services/api/main.py`, `services/api/tests/test_auth_mode_profile.py`

## Pass 1 — findings: 0

- `gate-integrity` — OK. Both CD workflows exit 1 when `DEPLOY_COMMAND` is empty or whitespace, and the placeholder step is later in the job. A skipped deploy has outcome `skipped`, so the rollback and the staging smoke notice do not run and do not call that an eval failure.
- `failure-mode-visibility` — OK. The step prints that the deploy is not wired and that `deploy-placeholder` is not called. The secret value is not printed.
- `ambiguous-signals` — OK. `refuse_auth_off_outside_dev` raises `AuthModeRefused` for unset, `production`, `staging`, and `prod`. Named dev profiles pass. `optional` and `required` still start in production. `/health` is unchanged and is not described as a Postgres check. Startup still logs a Fuseki or Postgres failure and continues. That is PB-065, still open.
- `channel-precedence` — OK. `off` remains the header and demo-actor mode. It is no longer available outside the five named profiles. The default when no issuer is set is still `off`, and the lifespan refuses it.
- `test-the-contract` — OK. `pytest services/api/tests/test_auth_mode_profile.py`: 4 passed.

This pass does not close PB-050 or PB-101. `ruff check .` on this tree is still 92 errors, including `ReferenceDocs` and API format. The security pack still has `RISK-EXAMPLE-001` and the example agency action. Those are separate rows.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked — unwired deploy fails; auth off outside dev raises; health is not claimed
Group 7 · Auth & session integrity    [x] checked — off is confined to named dev profiles
```

Gates run: `pytest services/api/tests/test_auth_mode_profile.py` (4 passed). `ruff check` on `auth.py` and the new test passed. `ruff format --check` on those files and `main.py` passed after formatting the test. Full-repo ruff was not made green.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `main.py`. The sign-off above is for this design's own work and is not repeated.

One import and one `include_router`. The refusal of auth mode `off` outside dev still runs in the lifespan, before serving. No workflow changed.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
