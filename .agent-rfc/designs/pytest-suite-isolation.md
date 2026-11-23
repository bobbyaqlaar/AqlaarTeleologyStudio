---
status: active
scope:
  - services/api/tests/test_get_write_auth.py
  - services/api/tests/test_engagement_config.py
  - services/api/tests/test_template_tracing.py
  - services/api/tests/test_template_store.py
---
# Pytest suite isolation

Full `pytest services/api/tests` fails 13 tests after the wizard slices. The step tests pass alone. Two leaks, both in the test process, not in the product gates.

## Problem

1. **Auth mode sticks for the whole session.** `test_get_write_auth.py` and `test_engagement_config.py` use `scope="session"` fixtures that set `OTS_AUTH_MODE=required` and rebind `sys.modules["auth"]` (and the routers). `AUTH_MODE` is read once at import. Teardown restores the env and drops those modules only when the entire pytest session ends. `test_step2` … `test_step6` then `from main import app` and get `401 Bearer token required`.
2. **Tenant id follows the shell.** `services/templates/tracing.py` `_tenant_id()` prefers `AGENT_TENANT_ID` / `TENANT_ID` over `.agenticframework/tenant.yaml`. This checkout's environment has `TENANT_ID=OntologyStudio` (`.env`). Template span tests assert `tenant.id` and `project.name` are `aqlaar-teleology-studio`.

## Approach

1. Change those fixtures from `session` to `module`. Teardown then runs at the end of that file, before later files import `main`. Also drop `main`, `agents_router`, and `initiative_draft` from `sys.modules` on teardown so a stale import cannot keep the required-mode `AUTH_MODE` binding.
2. Autouse monkeypatch on the template tracing and store tests: remove `TENANT_ID`, `AGENT_TENANT_ID`, and `AGENT_PROJECT_NAME` for the test so the span records `tenant.yaml`. Leave `AGENT_OWNER_ID` in place; the tracing test already allows that override.

## Pillars

- P1 applies — This design before the test edits.
- P2 applies — No new module or package. Fixture scope and env isolation only.
- P3 gap — PB-103. These tests already assert spans; this change does not add export wiring.
- P4 applies — Re-run `pytest services/api/tests` and expect the 13 failures gone.
- P7 applies — Tests stay typed enough for the existing suite. No new API models.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 n/a — No LLM route change.
- P11 applies — Env values are data. Tests stop treating a developer `.env` as the tenant contract.
- P12 applies — No secrets written. The fix removes tenant env overrides inside the test only.
- P13 applies — Auth tests still require a bearer in required mode. The 401 on step tests was the fixture leaking, not a weaker gate.
- P14 n/a — No pinned golden output changes.
- P15 applies — A required-mode fixture and a later optional/off import must not look the same. Module teardown makes the second import read the restored env.
- P16 applies — Fixture `finally` still restores env, drops modules, and drops the temp database. Module scope runs that `finally` before the next file.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — Step tests must see the same auth mode they set up, not a session fixture that is still inside its `yield`.
- `failure-is-not-a-result` — `401` on a step test is the auth fixture still active, not a failed engagement create.
- `ambiguous-signals` — `TENANT_ID` in the shell is an override. The span contract test measures `tenant.yaml` only when that override is absent.
- `gate-integrity` — Required-mode cases stay required. Isolation is restored by teardown, not by skipping the 401 assertion.
- `test-the-contract` — Template tests still assert the exported span's `tenant.id`, after the env override is removed.
