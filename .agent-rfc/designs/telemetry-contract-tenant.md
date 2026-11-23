---
status: done
scope:
  - services/templates/tracing.py
---
# The template spans, on plain OpenTelemetry against AgentSmith's telemetry contract

A governance-only change, directed by the owner on 2026-10-04: the template model itself stays
frozen; this changes how its spans are emitted, nothing about what it does. AgentSmith slice C5
(`.agent-rfc/designs/telemetry-contract.md` there) publishes telemetry as a contract — OTLP, a
catalogue of attributes, and `governance.telemetry.contract` on the Resource — so a tenant emits
with plain OpenTelemetry instead of importing AgentSmith's code.

## Problem

`services/templates/tracing.py` is OTS's only span code, and it imports `runtime.tracing`,
`runtime.tenancy` and `runtime.otlp` from the **vendored** `runtime/` — AgentSmith's code, in this
repository. Its committed code imports nothing else from `runtime/` (checked), so this file is the
one thing that keeps OTS's own code coupled to the vendored runtime.

## Approach

Rewrite the module on `opentelemetry-sdk` and `opentelemetry-exporter-otlp-proto-http` — both
already dependencies in `pyproject.toml` — keeping its public surface (`template_span`,
`set_attributes`, `configure_cli_tracing`, `flush`, `_runtime_or_none`, `NOT_EXPORTED`,
`_installed_export`) so no caller and no test changes:

- **Resource**: `service.name` and `project.name` (`tenant.name` from
  `.agenticframework/tenant.yaml` — not `AGENT_PROJECT_NAME`; missing raises), `environment` (`ENVIRONMENT`, unset or unknown → `production`,
  as before), `agent.owner_id` (`tenant.owner` only — not `AGENT_OWNER_ID`; missing raises), and
  **`governance.telemetry.contract: 1`**.
- **Every span**: `tenant.id` (`.agenticframework/tenant.yaml` `tenant.id` only — not `TENANT_ID`), `agent.role`,
  **`run.id`** (one per process — a CLI invocation is a run), `agent.name`, `agent.step`,
  `agent.kind`, `agent.duration_ms`, `agent.error` on failure — the names the runtime used, now the
  catalogue's.
- **Endpoint**: `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, then `OTEL_EXPORTER_OTLP_ENDPOINT` (with the
  `/v1/traces` suffix not doubled), then `AGENT_PHOENIX_ENDPOINT`, which this repository's CD sets.
  The endpoint `agentsmith dashboard start` records on a machine is no longer read — it is
  AgentSmith's machine state, not this repository's configuration.
- **No redactor**: the spans carry ids and counts only, never pack content, so no payload attribute
  exists to redact; the module's docstring keeps that as the rule for anything added later.

Not committed: the file is part of the uncommitted template work, which stays as it is.

## Pillars

- P1 applies — `.agent-rfc/designs/telemetry-contract-tenant.md` is this record; the owner directed the change; the code follows it.
- P2 applies — `services/templates/tracing.py` is the one file; its public surface is unchanged and `pyproject.toml` already lists both OpenTelemetry packages, so no dependency is added.
- P3 applies — `services/templates/tracing.py` emits the same `agent.template.<step>` spans with `tenant.id`, `agent.role`, `agent.name`, `project.name`, `environment`, `agent.owner_id`, and adds `run.id`; `llm.model_name` stays a declared gap (no LLM is called on these paths).
- P4 applies — `services/api/tests/test_template_tracing.py` asserts identity on exported spans and passes unchanged; AgentSmith's `agentsmith conformance --port telemetry --emitter` judges the CLI once C5 ships.
- P7 n/a — no model, handler or type surface changes.
- P8 applies — `services/templates/tracing.py` resolves the endpoint from the standard `OTEL_EXPORTER_OTLP_*` variables in the order `runtime/otlp.py` uses, without importing it; the machine-recorded dashboard endpoint is no longer a source.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — reads only this repository's own `tenant.yaml` and environment variables.
- P12 n/a — no credential; a collector credential goes in `OTEL_EXPORTER_OTLP_HEADERS`, read by the exporter, never by this module.
- P13 n/a — no check weakened; tracing stays fail-open and never changes a step's result.
- P14 n/a — no fixture or baseline changes.
- P15 applies — `services/templates/tracing.py` keeps its notice: exporting, not exported, or a provider installed elsewhere — never silent.
- P16 applies — `services/templates/tracing.py` degrades to a no-op span when OpenTelemetry cannot be imported, warned once, as before.

## Deviations

none

## Dependencies

none — `opentelemetry-sdk` and `opentelemetry-exporter-otlp-proto-http` are already in `pyproject.toml`.

## Levers

- `single-source-of-truth` — the attribute names are AgentSmith's published catalogue's, not a second list.
- `declared-vs-enforced` — the contract attribute says which shape these spans claim, and AgentSmith's conformance checks it.
- `failure-is-not-a-result` — "not exported" is said, never silent.
