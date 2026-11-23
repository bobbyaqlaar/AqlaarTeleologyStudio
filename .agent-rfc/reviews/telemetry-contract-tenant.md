# Review — telemetry-contract-tenant

Design: `.agent-rfc/designs/telemetry-contract-tenant.md`
Levers: `docs/review-levers.md`

## Pass 1 — findings: 0

Read `services/templates/tracing.py` against the design and against what it replaced, line by
line: the Resource (project, environment, owner — env over `tenant.yaml`, as the runtime resolved
it — and the contract attribute); every span's identity (`tenant.id` from `AGENT_TENANT_ID`,
`TENANT_ID`, then `tenant.yaml`; `agent.role`; the new per-process `run.id`); `agent.step`,
`agent.kind`, `agent.duration_ms` and `agent.error` with the names and meaning `agent_span` gave
them; the endpoint order, with the `/v1/traces` suffix not doubled; the notice that describes the
provider actually installed; the no-op span, warned once, when OpenTelemetry cannot be imported.
No `runtime.` import remains in `services/templates/`. The public surface is unchanged, so no
caller and no test changed.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      none — test_template_tracing.py (6) passes unchanged
Mutation-checked:          yes — tenant.id stamping removed → 4 of 6 tracing tests fail
Fixtures re-pinned:        n/a
Gates run locally:         test_template_tracing.py (6 passed), ruff check (tracing.py)
Not committed:             part of the uncommitted, frozen template work; AgentSmith's
                          `agentsmith conformance --port telemetry --emitter` judges the
                          CLI once C5 ships
```
