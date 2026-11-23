# Review — tenant-id-declaration

Design: `.agent-rfc/designs/tenant-id-declaration.md`

**Files:** `runtime/tenancy.py`, `runtime/worker.py`, `runtime/trace_redactor.py`, `services/templates/tracing.py`, `scripts/_shared.py`, `services/api/tests/test_tenant_id.py`, `test_template_tracing.py`, `test_template_store.py`

## Pass 1 — findings: 0

- `single-source-of-truth` — OK. `resolve_tenant_id` and template `_tenant_id` read `.agenticframework/tenant.yaml` `tenant.id`. Ambient `TENANT_ID` / `AGENT_TENANT_ID` are not consulted. Explicit argument still names one request.
- `one-catalog` — OK. `scripts/_shared._tenant_id` already read that file. Template tracing still does not import `runtime`.
- `provenance-and-precedence` — OK. Ladder is explicit argument, then the yaml declaration, then `TenantUnresolvedError`. Worker and redactor comments match.
- `ambiguous-signals` — OK. Tests set `TENANT_ID=OntologyStudio` and `AGENT_TENANT_ID=other-tenant` and still expect `aqlaar-teleology-studio`. A missing declaration raises; it does not become the env value.
- `test-the-contract` — OK. Span attribute and `resolve_tenant_id()` are the asserted values.
- `gate-integrity` — OK. No threshold moved. Full suite: 192 passed.

## Pass 2 — findings: 0

- `single-source-of-truth` — OK. Overlap only: template spans and `_shared` still ignore `TENANT_ID`. `project.name` and `agent.owner_id` are now the same file, recorded in `.agent-rfc/reviews/tenant-name-owner.md`. No tenant-id finding.

## Pass 3 — findings: 0

- `ambiguous-signals` — OK. Overlap only: a missing `tenant.name` or `tenant.owner` now raises. `tenant.id` still raises from `resolve_tenant_id`. No tenant-id finding.

## Pass 4 — findings: 0

This tree has no `runtime/` and no `scripts/`. Passes 1–3 described those readers. They are not a voucher for this commit.

- `single-source-of-truth` — OK. `services/api/tests/test_tenant_id.py` imports `services.templates.tracing` only. `_tenant_id()` is `aqlaar-teleology-studio` while `TENANT_ID` and `AGENT_TENANT_ID` are set to other values.
- `provenance-and-precedence` — OK. `resource_attributes()` uses `tenant.name` and `tenant.owner` while `AGENT_PROJECT_NAME` and `AGENT_OWNER_ID` name something else.
- `ambiguous-signals` — OK. A missing `tenant.name` or `tenant.owner` raises `TenantDeclarationError`. A missing `tenant.id` still returns None from `_tenant_id` (PB-107). This pass does not call that None a success, and the test does not assert it.
- `test-the-contract` — OK. `pytest services/api/tests/test_tenant_id.py`: 3 pass.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no auth or session path

Tests added:           services/api/tests/test_tenant_id.py
Mutation-checked:      not run — mutation_check still pins resolve_tenant_id, not raw TENANT_ID
Fixtures re-pinned:    n/a — no golden file change
Gates run:             uv run pytest services/api/tests — 192 passed
```
