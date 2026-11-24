---
status: active
scope:
  - services/api/tests/test_governance_ci.py
---
# Lock the governance CI steps so they cannot swallow a failure

## Problem

PB-104 T3 removes `continue-on-error` and `|| true` from the governance CI steps. Those steps already call the declared provider and do not carry either bypass. The fairness eval still has an opt-in `continue-on-error`. That knob is not a governance step.

Nothing in this slice makes a red check green. Local `kg check` exits 1 and rewrites the graph; that file was put back. Local `rules check` exits 1 against AgentSmith 4.0.1, while CI installs the v3.0.0 action. GitHub has not run this `main`. The bypass sweep and `pre-commit` / `pre-push` stay the G3 gap.

## Approach

- A test reads the three governance workflows and fails if a non-comment line is `continue-on-error` or contains `|| true`.
- The same scanner is shown a swallowed step, so the test can fail.
- `eval-fairness.yml` is not in that list.
- The backlog records the two local failures, the G3 gap, and that GitHub has not run this `main`. PB-104 stays open.

## Pillars

- P1 applies — This design before the test.
- P2 applies — No new package. The test reads the workflow text.
- P3 gap — PB-103. No new span.
- P4 applies — The scanner test fails on a swallowed step, and the workflow test fails if a bypass returns.
- P7 n/a — No API model or route.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — The workflows are repository files, not retrieved documents.
- P12 applies — The test prints no secret.
- P13 applies — A bypass in those workflows fails the test. The test does not make `kg check` or `rules check` pass.
- P14 n/a — No fixture re-pin. The graph the local check rewrote is not committed.
- P15 applies — No bypass is not a passing knowledge graph, and not a passing rules check. Those exits stay named in the backlog.
- P16 applies — The failed local checks stay failed. This slice does not rewrite the graph or the rule files to turn them green.

## Deviations

none

## Dependencies

none

## Levers

- `gate-integrity` — The governance workflows cannot hide a non-zero exit behind `continue-on-error` or `|| true`.
- `guards-must-be-able-to-fail` — The scanner reports a hit on a sample swallowed step.
- `ambiguous-signals` — Absence of a bypass is not a green `kg check` or a green `rules check`.
