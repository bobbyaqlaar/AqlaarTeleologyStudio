---
status: active
scope:
  - runtime/tracing.py
  - services/templates/tracing.py
  - scripts/_shared.py
  - scripts/agent_logger.py
  - scripts/local_agent_stack.py
  - scripts/multi_agent_system.py
  - scripts/promote-learning.py
  - scripts/sync-ui-feedback.py
  - scripts/verify_system.py
  - scripts/generate-ide-config.py
  - services/api/tests/test_template_tracing.py
  - services/api/tests/test_template_store.py
  - services/api/tests/test_tenant_id.py
---
# Project name and owner come from tenant.yaml

## Problem

`tenant.id` now comes from `.agenticframework/tenant.yaml`. The two fields beside it do not.

- Runtime spans resolve `tenant.name` and `tenant.owner` through `runtime.config.resolve`, which still accepts `AGENT_PROJECT_NAME` and `AGENT_OWNER_ID` (`.env`, then the file, then the shell).
- Template spans read those env vars first and the file second. The tracing test allows a shell `AGENT_OWNER_ID` to win, and it deletes `AGENT_PROJECT_NAME` so the file can be seen.
- `scripts/agent_logger.py` names the project from the git remote (`AqlaarTeleologyStudio`). Spans use `tenant.name` (`aqlaar-teleology-studio`).
- `scripts/multi_agent_system.py`, `local_agent_stack.py`, `promote-learning.py`, and `sync-ui-feedback.py` read `AGENT_OWNER_ID` and, when it is absent, stamp `unknown` or `phoenix-sync`.
- `scripts/generate-ide-config.py` prefers `AGENT_OWNER_ID` over `tenant.owner`, then `unknown@unknown`.
- `scripts/verify_system.py` fails unless `AGENT_OWNER_ID` is exported. A repo whose only owner is `tenant.owner` fails that check.

CI sets `AGENT_OWNER_ID` to `ci@agenticframework`. Template spans would record that address. Runtime spans would record `tenant.owner`. One process, two owners.

## Approach

`tenant.name` is the project name. `tenant.owner` is the owner. `AGENT_PROJECT_NAME` and `AGENT_OWNER_ID` are not read.

- `runtime.tracing.resource_attributes` calls `resolve` without an env var and without a default. A missing `tenant.name` or `tenant.owner` raises `LookupError`. An explicit `project_name` argument still names one process. It does not fill in a missing owner.
- Template `resource_attributes` reads `tenant.name` and `tenant.owner` from the file it already parses. A missing key raises `TenantDeclarationError`. `configure_cli_tracing` does not turn that into a "spans not exported" notice. The module still does not import `runtime`. `service.name` stays a copy of the project name.
- `scripts/_shared.require_tenant_value` reads one key from the same `tenant:` block as `_tenant_id` and raises `RuntimeError` when the key is absent. Script readers use it for `name` and `owner`.
- `agent_logger` project is `tenant.name`. Owner is `tenant.owner`. No directory name, no git email, no `unknown`.
- Pipeline spans require both keys unless the caller passed `project_name`. That argument does not replace a missing owner.
- `promote-learning` and the Phoenix sync use `tenant.owner` when the caller does not pass a person. A missing declaration raises before a row is written.
- IDE config uses the CLI argument, else the file. A missing `tenant.name` or `tenant.owner` exits 1. No git remote, no `unknown@unknown`.
- `verify_system` fails when `tenant.name` or `tenant.owner` is absent. A missing `tenant.owner_name` stays a warning. This file does not declare `owner_name`, and that field is not the project or the owner.
- Tests set `AGENT_PROJECT_NAME=OtherProject` and `AGENT_OWNER_ID=other@example.com` and expect `aqlaar-teleology-studio` and `bobbyaqlaar@gmail.com`.

`environment` stays the `ENVIRONMENT` variable. The general `resolve` ladder is unchanged for budget and other settings. `.env` is not edited. CI may still export `AGENT_OWNER_ID`; identity code does not consult it.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. Readers that already exist share `_tenant_value` or the file they already open.
- P3 gap — PB-103. Spans already emit `project.name` and `agent.owner_id`. This does not add an exporter.
- P4 applies — Template span test and `test_tenant_id.py` set a conflicting env and assert the file.
- P7 applies — Existing Python. No new API model.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 n/a — No LLM route change.
- P11 applies — The values are data from the yaml file, not interpolated into a command.
- P12 applies — No secret. `AGENT_OWNER_ID` in CI and in the k8s secret example is left in place and ignored for identity.
- P13 applies — Tests assert the declared name and owner while the env vars are set. Deleting the env is not what makes them pass.
- P14 n/a — No golden fixture shape change.
- P15 applies — `unknown`, `phoenix-sync`, and `unknown@unknown` are no longer written as an owner. A missing `tenant.name` or `tenant.owner` is an error, not an empty attribute.
- P16 applies — There is no substitute value. `LookupError`, `TenantDeclarationError`, or `RuntimeError` is the failure. `verify_system` fails the check. `configure_cli_tracing` re-raises the declaration error instead of returning a notice.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — `tenant.name` and `tenant.owner` are the project and the owner.
- `one-catalog` — Runtime spans, template spans, and scripts read that file.
- `provenance-and-precedence` — Explicit argument, then the yaml declaration. Ambient env is not in the ladder.
- `declared-vs-enforced` — `verify_system` checks `tenant.owner` in the file, not an exported variable.
- `environment-parity` — A shell or CI `AGENT_OWNER_ID` does not retarget the span. Dev and CI record the same owner.
- `ambiguous-signals` — `unknown` is not an owner. A missing `tenant.owner_name` is a warning.
- `test-the-contract` — The test sets the conflicting env and asserts the span attribute.
