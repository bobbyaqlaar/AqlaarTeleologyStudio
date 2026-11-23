# Review — pytest-suite-isolation

Design: `.agent-rfc/designs/pytest-suite-isolation.md`

**Files:** `services/api/tests/test_get_write_auth.py`, `test_engagement_config.py`, `test_template_tracing.py`, `test_template_store.py`

## Pass 1 — findings: 0

- `environment-parity` — OK. Auth fixtures are module-scoped. `finally` restores `OTS_AUTH_MODE` and drops `main` / `agents_router` / `initiative_draft` before the next file imports `main`.
- `failure-is-not-a-result` — OK. Step 2–6 creates are no longer 401 from a fixture that is still inside `yield`.
- `ambiguous-signals` — OK. Template tests drop `TENANT_ID`, `AGENT_TENANT_ID`, and `AGENT_PROJECT_NAME`. `AGENT_OWNER_ID` still wins, as the tracing test already allows.
- `gate-integrity` — OK. Required-mode cases still expect 401 without a bearer. Full suite: 189 passed.
- `test-the-contract` — OK. Span `tenant.id` still asserted as `aqlaar-teleology-studio` after the shell override is removed.
- Groups 1, 3, 5, 7 — N/A. No product code, no screen, no session channel. Auth tests unchanged in what they assert.

## Sign-off

```
Group 1 · DRY & shared code           [x] n/a — test isolation only, no shared helper extracted
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] n/a — no product path change
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] checked

Tests added:           none — existing suite now 189 passed
Mutation-checked:      not run — full pytest services/api/tests is the check
Fixtures re-pinned:    n/a — no golden file change
Gates run:             uv run pytest services/api/tests — 189 passed
```

## Pass 2 — findings: 0

- `ambiguous-signals` — OK. The template fixtures now set `TENANT_ID=OntologyStudio` and `AGENT_TENANT_ID=other-tenant` and still expect `aqlaar-teleology-studio`. Deleting the env is no longer what makes the assertion pass. The product change is `tenant-id-declaration`.
- `test-the-contract` — OK. Span `tenant.id` is still the declared id. Full suite: 192 passed.

## Pass 3 — findings: 0

- `environment-parity` — OK. The template fixtures now also set `AGENT_PROJECT_NAME=OtherProject` and `AGENT_OWNER_ID=other@example.com`. The span still records `tenant.name` and `tenant.owner`. Product change is `tenant-name-owner`.

## Pass 4 — findings: 0

- `ambiguous-signals` — OK. A template span with an empty declaration raises `TenantDeclarationError` instead of using the repo directory. Product change is `tenant-name-owner`.
