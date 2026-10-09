---
status: done
scope:
  - .github/workflows/eval-scorecard.yml
  - .github/workflows/eval-fairness.yml
  - .github/workflows/eval-hallucination.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - .cursorrules
---
# The evals by their declared provider (AgentSmith 2.2.3, contract/evals/v1)

A governance-only change: how AgentSmith governs this repository, nothing of its core function,
which stays frozen. AgentSmith publishes the evals contract (v2.2.0, 2026-10-07; adopt at 2.2.1 or
later): a tenant's datasets, judged by the provider it declares. The `agentsmith sync` commit before
this one moved the launcher (`process-gate evals run`) and the declaration (an `evals` port).

## Problem

Measured on `main`, 2026-10-09, from CI run of 39e594c:

- **The three eval jobs have never graded anything.** This repository has no `models.yaml`, so the
  judge is AgentSmith's default, `falcon3:3b` on Ollama, which CI does not have: every call is
  "connection refused", `run-evals.py` reports NO VERDICT, and the jobs are green.
- **The data is not this repository's.** `golden_evals.json` holds AgentSmith's three seed cases with
  no `actual_output`, so AgentSmith's code-generation pipeline writes the outputs being judged; there
  is no fairness or hallucination dataset here at all, and those jobs judge AgentSmith's base
  fixtures. A green eval job here has never been evidence about this application.
- **They run the vendored `run-evals.py` by path**, with bars set from environment variables.
- The gates workflow's setup step is still `@v2.1.0`; the syncs move the declaration's.

## Approach

- **CI asks the declared provider.** Each eval workflow installs the provider through
  `bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@v2.2.3` — the step the gates workflow
  uses — and runs `bash .githooks/process-gate evals run --suite <suite>`. The launcher maps the
  scorecard: only a pass passes. The vendored script, its dependency install and the environment bars
  go; the bars are the provider's defaults (0.80, 0.05), the values the variables always held here.
- **What is true is declared.** Under the contract each suite is `not_gradable` — no dataset of this
  repository's own with its application's outputs — and closed by default. `providers.json`'s `evals`
  port names `not_gradable: warn` and `no_verdict: warn` for golden, fairness and hallucination (owner
  decision, 2026-10-09): each job stays green with a warning that the suite proves nothing on that
  commit, which is what it has always proved, now said. Writing the datasets and producing the
  outputs is the application's work, for when its core unfreezes.
- **The jobs' own knobs stay**: the fairness job's opt-in `continue-on-error`, the callers in
  `ci-python-fastapi.yml`, and the upload steps (now every suite's result file).
- **One release**: the gates workflow's setup step moves to `@v2.2.3`; `tenant.yaml` says `2.2.3`;
  the rule files are rendered again by the 2.2.3 rules provider (`.cursorrules` carries the
  provider's version in its header, so the pin move changes it).

**Deliberately not done:** the vendored refresh both syncs staged (it leaves with C9's vendoring
retirement, as last time); `eval-security.yml` and `eval-ttft-live.yml` (C7 and the ops records);
anything in the uncommitted template work in the main working tree, which this change was made apart
from (a separate worktree from `main`).

## Pillars

- P1 applies — `.agent-rfc/designs/evals-contract.md` records the measurements and the owner's decision on how the suites report before any workflow changes.
- P2 applies — `.github/workflows/eval-scorecard.yml` and its two siblings call the launcher the sync wrote, through the setup step the gates workflow already uses; no new code.
- P3 applies — `.github/workflows/eval-scorecard.yml`'s provider wraps each run in a `gate.evals_run` span with the suite and verdict.
- P4 applies — `.github/workflows/eval-hallucination.yml` and its siblings fail on a `fail` or no answer; `not_gradable` and `no_verdict` warn by declaration instead of reading as an unqualified green.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring changes.
- P9 n/a — no orchestration.
- P10 n/a — no model routing change; no judge is configured here.
- P11 n/a — no new untrusted input.
- P12 applies — `.github/workflows/eval-scorecard.yml` passes provider keys by secret name only, as before; none is set today.
- P13 applies — `.agenticframework/providers.json` makes the two warnings reviewed declarations; nothing that failed before passes now.
- P14 n/a — no fixture changes; `golden_evals.json` stays as it is.
- P15 applies — `.agenticframework/providers.json` turns a green that meant "never graded" into a warning that says so.
- P16 applies — `.agenticframework/providers.json` is the one place to remove the warnings once this repository has datasets of its own.

## Deviations

none

## Dependencies

none — the eval workflows stop installing their own Python packages; the setup step installs the provider.

## Levers

- `failure-is-not-a-result` — a suite that judged nothing says so, every run.
- `declared-vs-enforced` — the provider CI asks is the one the declaration names, with its exceptions declared.
- `docs-match-behaviour` — a green eval job here stops implying a graded application.
