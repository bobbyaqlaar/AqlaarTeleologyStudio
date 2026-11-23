# Review — tenant-config-home

Design: `.agent-rfc/designs/tenant-config-home.md`

**Files:** `.github/workflows/ci-python-fastapi.yml`, `cd-staging.yml`, `cd-production.yml`, `eval-scorecard.yml`, `eval-fairness.yml`, `eval-hallucination.yml`, `runtime/k8s/dedicated-tenant/configmap.yaml`, `secret.yaml.example`

## Pass 1 — findings: 0

- `single-source-of-truth` — OK. `TENANT_ID` is gone from `.env`. `AGENT_OWNER_ID` is gone from the workflows and the secret example. The ConfigMap no longer injects `TENANT_ID`.
- `one-catalog` — OK. `tenant.id` and `tenant.owner` remain in `.agenticframework/tenant.yaml`. `{{TENANT_ID}}` remains only as the `render.sh` namespace token.
- `ambiguous-signals` — OK. `ci@agenticframework` and `cd@agenticframework` are no longer set as an owner.
- `provenance-and-precedence` — OK. `ENVIRONMENT=development` remains in `.env`. Identity keys do not.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no auth or session path

Tests added:           none — no code path change
Mutation-checked:      not run — identity tests already ignore these variables
Fixtures re-pinned:    n/a — no golden file change
Gates run:             not re-run — workflow and manifest text only
```
