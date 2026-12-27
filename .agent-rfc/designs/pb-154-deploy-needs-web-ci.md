---
status: active
scope:
  - .github/workflows/cd-production.yml
  - .github/workflows/cd-staging.yml
  - .github/scripts/require-ci-success.sh
  - services/api/tests/test_ci_workflow_refs.py
  - docs/**
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-154 — a deploy could go out while the web CI is red

## Problem

Both deploy workflows start when the Python CI succeeds, and look at nothing
else. The web CI is a separate workflow, so with deploys switched on, a commit
whose web build fails would still ship. Found while building PB-153; no deploy
has ever run. The owner asked for it on 2026-12-27.

## Approach

The Python CI stays the only trigger. Right after checkout, the deploy job runs
`.github/scripts/require-ci-success.sh`, which reads the newest push run of
`ci-web.yml` for the same commit and branch:

| Web CI | Deploy |
|---|---|
| succeeded | goes on |
| still running, not listed yet, or GitHub did not answer | asks again, for up to 15 minutes, then **fails** |
| failed, cancelled, anything else | **fails** at once |

- **Not a second `workflow_run` trigger.** That starts one run per CI, and when
  both have finished each sees two successes: the commit is deployed twice.
- **Fails, not skipped.** A job that ends green without deploying is what PB-070
  forbids, and the commit is red already.
- Measured over the last six pushes, web finishes before Python every time, so
  the wait is normally one question.
- One script, because production and staging need the same answer, and a script
  can be run by a test.

## Pillars

- P1 applies — this record, before the edits.
- P2 applies — `gh`, which GitHub's runner has; no action or package added.
- P3 n/a — no product path.
- P4 applies — the script is run against a fake `gh` for each answer; seen red first, then mutation-checked, then run against GitHub itself.
- P7 applies — bash with `set -euo pipefail`; typed Python tests.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model.
- P11 applies — GitHub's answer is compared with fixed words and never run.
- P12 applies — the job's own `GITHUB_TOKEN`, with `actions: read` added; nothing is printed.
- P13 applies — adds a condition to deploying; removes none.
- P14 applies — the knowledge graph fixture is rebuilt.
- P15 applies — the message names the workflow, the commit and what was found.
- P16 applies — re-run the web CI until it is green, then re-run the deploy.

## Deviations

none

## Dependencies

none

## Levers

- `gate-integrity` — every blocking CI now stands before a deploy.
- `retry-bounds` — the wait ends, and ends in a refusal.
- `no-copy-paste` — one script for both workflows.
- `out-of-order-and-repeated` — either CI may finish first; the commit is deployed once.
