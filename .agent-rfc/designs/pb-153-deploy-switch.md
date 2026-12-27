---
status: active
scope:
  - .github/workflows/cd-production.yml
  - .github/workflows/cd-staging.yml
  - services/api/tests/test_ci_workflow_refs.py
  - README.md
  - docs/**
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-153 — a deploy that is not set up is attempted on every push

## Problem

`cd-production.yml` runs after every green CI on `main` and fails at "Refuse an
unwired production deploy", because `DEPLOY_COMMAND` is unset. Measured
2026-12-27: the last four runs all failed. PB-070 chose the failure over a green
run that had deployed nothing. The result is a red X on every good push, which
teaches people to ignore the one that will matter. `cd-staging.yml` is the same
on `develop`. The owner asked for it to be fixed on 2026-12-27.

## Approach

One repository variable per environment, read in the job's own `if`:
`DEPLOY_PRODUCTION_ENABLED` and `DEPLOY_STAGING_ENABLED`, each `true` to deploy.

| Switch | `DEPLOY_COMMAND` | Run |
|---|---|---|
| not `true` | any | **skipped**: no runner, no build, no login |
| `true` | unset | **fails**, PB-070's guard, unchanged |
| `true` | set | deploys |

A job's `if` cannot read a secret, so `DEPLOY_COMMAND` itself cannot be the
switch. It has to be a *repository* variable: an environment's variables are not
there yet when the `if` is read. A skipped job is reported as skipped, not as a
success, so nothing claims a deploy.

## Pillars

- P1 applies — this record, before the edits.
- P2 applies — GitHub's own variables and `if`; no action or script added.
- P3 n/a — no product path.
- P4 applies — a test pins the switch and the guard in both files; seen red first, then mutation-checked.
- P7 applies — workflow YAML and a typed Python test.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model.
- P11 n/a — reads no outside text.
- P12 applies — the switch is not a secret; `DEPLOY_COMMAND` stays one and is never printed.
- P13 applies — the refusal stays and is now pinned by a test, which it was not. No CI gate is touched.
- P14 applies — the knowledge graph fixture is rebuilt.
- P15 applies — skipped means "not set up", failed means "set up wrongly or broken". Before, failed meant both.
- P16 applies — unset the variable and deploys stop at the next push.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — a red deploy means something is wrong again.
- `check-that-fires-on-everything` — a check that fails on every push reports nothing.
- `gate-integrity` — still no way to a green run without a deploy command.
- `grep-for-siblings` — staging has the same fault and gets the same switch.
