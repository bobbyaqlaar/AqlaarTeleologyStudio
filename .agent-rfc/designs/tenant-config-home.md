---
status: active
scope:
  - .github/workflows/ci-python-fastapi.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/cd-production.yml
  - .github/workflows/eval-scorecard.yml
  - .github/workflows/eval-fairness.yml
  - .github/workflows/eval-hallucination.yml
  - runtime/k8s/dedicated-tenant/configmap.yaml
  - runtime/k8s/dedicated-tenant/secret.yaml.example
---
# Tenant identity is not an environment variable

## Problem

`tenant.id`, `tenant.name`, and `tenant.owner` are declared in `.agenticframework/tenant.yaml`. Copies remain elsewhere.

- This checkout's `.env` sets `TENANT_ID`. The API loads that file. Python no longer reads the variable, so the line is a second, unused identity.
- GitHub workflows set `AGENT_OWNER_ID` to `ci@agenticframework` or `cd@agenticframework`. Each tenant is its own GitHub project, so that value is not selecting among tenants. It is a second owner for this one repo.
- The dedicated-cluster ConfigMap injects `TENANT_ID` into the pod. The secret example asks for `AGENT_OWNER_ID`. Python does not read either for identity.

`ENVIRONMENT` is an instance fact (dev or prod). It stays in `.env`.

## Approach

Delete the unused identity assignments.

- Remove `TENANT_ID` from `.env`. That file is gitignored and not gated. Leave every other line, including `ENVIRONMENT`.
- Remove `AGENT_OWNER_ID` from the workflow `env:` blocks.
- Remove the ConfigMap `TENANT_ID` entry and the secret example's `AGENT_OWNER_ID`.
- Leave `{{TENANT_ID}}` in namespace names and in `render.sh`. That token is the chart's render argument, filled from the one tenant this repo deploys. It is not a second declaration the process reads back.

No Python behavior changes. Existing tests already set these variables and still expect `tenant.yaml`.

## Pillars

- P1 applies — This design before the gated edits.
- P2 applies — No new package. Lines deleted.
- P3 gap — PB-103. No exporter change.
- P4 n/a — No code path change. `test_tenant_id.py` already proves a set `TENANT_ID` and `AGENT_OWNER_ID` do not select the tenant.
- P7 n/a — No API model change.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 n/a — No LLM route change.
- P11 applies — Workflow and manifest text only. No new command interpolation.
- P12 applies — No secret is written. The `.env` edit removes one non-secret identity line and does not print the rest of the file.
- P13 applies — Nothing is retargeted. The declaration in `tenant.yaml` remains the only identity.
- P14 n/a — No fixture change.
- P15 applies — `ci@agenticframework` is no longer present as an owner. A missing `tenant.owner` still fails in code.
- P16 n/a — No recovery path. The variables were already ignored.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — Tenant id and owner live in `tenant.yaml`.
- `one-catalog` — Workflows and the pod env stop carrying a second copy.
- `ambiguous-signals` — `ci@agenticframework` is not this tenant's owner.
- `provenance-and-precedence` — `ENVIRONMENT` stays in `.env`. Identity does not.
