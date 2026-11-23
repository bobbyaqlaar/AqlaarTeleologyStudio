# Review — tenant-name-owner

Design: `.agent-rfc/designs/tenant-name-owner.md`

**Files:** `runtime/tracing.py`, `services/templates/tracing.py`, `scripts/_shared.py`, `scripts/agent_logger.py`, `scripts/local_agent_stack.py`, `scripts/multi_agent_system.py`, `scripts/promote-learning.py`, `scripts/sync-ui-feedback.py`, `scripts/verify_system.py`, `scripts/generate-ide-config.py`, `services/api/tests/test_tenant_id.py`, `test_template_tracing.py`, `test_template_store.py`

## Pass 1 — findings: 0

- `single-source-of-truth` — OK. `project.name` is `tenant.name`. `agent.owner_id` is `tenant.owner`. `AGENT_PROJECT_NAME` and `AGENT_OWNER_ID` are not read.
- `one-catalog` — OK. Runtime spans use `resolve` with no env var. Template spans read the file they already parse and still do not import `runtime`. Scripts use `_tenant_value`.
- `provenance-and-precedence` — OK. An explicit `project_name` argument still names one process. Otherwise the file, then the repo directory for a missing name. A missing owner is omitted, not invented.
- `declared-vs-enforced` — OK. `verify_system` requires `tenant.owner` in the file. Missing `tenant.owner_name` is a warning.
- `environment-parity` — OK. Tests set `AGENT_PROJECT_NAME=OtherProject` and `AGENT_OWNER_ID=other@example.com` and still expect `aqlaar-teleology-studio` and `bobbyaqlaar@gmail.com`.
- `ambiguous-signals` — OK. `unknown`, `phoenix-sync`, and `unknown@unknown` are no longer written as an owner.
- `test-the-contract` — OK. Span `project.name`, `service.name`, and `agent.owner_id` are asserted. Full suite: 194 passed.
- `gate-integrity` — OK. No threshold moved. `environment` is still the `ENVIRONMENT` variable.

## Pass 2 — findings: 0

- `ambiguous-signals` — OK. A missing `tenant.name` or `tenant.owner` raises `LookupError`, `TenantDeclarationError`, or `RuntimeError`. No directory name, git remote, git email, or blank owner is substituted. An explicit project name still does not fill in a missing owner.
- `when-the-fallback-fails` — OK. `configure_cli_tracing` reads the declaration before its fail-open handler, so a missing field is not turned into "spans are NOT exported".
- `test-the-contract` — OK. Full suite: 196 passed.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no auth or session path

Tests added:           services/api/tests/test_tenant_id.py covers project name and owner
Mutation-checked:      not run — full pytest services/api/tests is the check
Fixtures re-pinned:    n/a — no golden file change
Gates run:             uv run pytest services/api/tests — 196 passed
```
