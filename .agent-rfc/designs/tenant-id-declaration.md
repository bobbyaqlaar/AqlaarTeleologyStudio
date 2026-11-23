---
status: active
scope:
  - runtime/tenancy.py
  - runtime/worker.py
  - runtime/trace_redactor.py
  - services/templates/tracing.py
  - scripts/_shared.py
  - services/api/tests/test_template_tracing.py
  - services/api/tests/test_template_store.py
  - services/api/tests/test_tenant_id.py
---
# Tenant id is the declaration in tenant.yaml

## Problem

Code that stamps `tenant.id` does not read one declaration.

- `runtime/tenancy.resolve_tenant_id` uses an explicit argument, then `AGENT_TENANT_ID`, then `TENANT_ID`, then `.agenticframework/tenant.yaml`.
- `services/templates/tracing._tenant_id` repeats that env-then-yaml order with its own parser.
- `scripts/_shared._tenant_id` reads only `tenant.yaml`.

This checkout's `.env` sets `TENANT_ID=OntologyStudio`. `main.py` and the worker load that file. Spans and the budget ledger then say `OntologyStudio` while scripts and `tenant.yaml` say `aqlaar-teleology-studio`. Two identities for one repo. The pytest fix that deletes those env vars only hides the split inside two tests.

## Approach

`tenant.id` in `.agenticframework/tenant.yaml` is the tenant this code identifies. Every reader uses that file.

- `resolve_tenant_id`: explicit argument (one request on a shared worker), else `tenant.yaml`, else raise. No `TENANT_ID` or `AGENT_TENANT_ID`.
- `services/templates/tracing._tenant_id`: the same file only. It stays free of a `runtime` import (telemetry-contract-tenant). It drops the env branch.
- `scripts/_shared._tenant_id`: already the yaml file. Docstring names that file as the only declaration.
- Worker docstring matches.
- Tests set `TENANT_ID=OntologyStudio` and `AGENT_TENANT_ID=other-tenant` and assert the span and `resolve_tenant_id()` are still `aqlaar-teleology-studio`. An explicit argument still wins.

Dedicated-cluster manifests may still inject `TENANT_ID` into a pod. That variable no longer retargets the ledger. A different tenant ships a different `tenant.yaml`.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. One existing declaration, three readers already present.
- P3 gap — PB-103. Template spans already emit `tenant.id`. This does not add an exporter.
- P4 applies — `test_tenant_id.py` plus the template span tests with a hostile env.
- P7 applies — Existing Python. No new API model.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 n/a — No LLM route change.
- P11 applies — The id is data from the yaml file, not interpolated into a command.
- P12 applies — No secret. `.env` `TENANT_ID` is left on disk and ignored for identity.
- P13 applies — Unresolved tenant still raises. Explicit argument still overrides. Tests assert the declared id under a conflicting env, so deleting the env is not what makes them pass.
- P14 n/a — No golden fixture shape change.
- P15 applies — `OntologyStudio` in the environment and `aqlaar-teleology-studio` on the span are no longer the same slot. Missing yaml still raises, it does not become the env value.
- P16 applies — `TenantUnresolvedError` still fires when the declaration is absent. Callers that already catch it keep that path.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — `tenant.yaml` `tenant.id` is the identity. Env is not a second one.
- `one-catalog` — scripts, runtime, and template spans read that file.
- `ambiguous-signals` — A shell `TENANT_ID` must not be reported as the declared tenant.
- `provenance-and-precedence` — Explicit argument, then the yaml declaration. Env is not in the ladder.
- `test-the-contract` — The test sets the conflicting env and asserts the span attribute.
