---
status: active
scope:
  - .github/workflows/ci-python-fastapi.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/cd-production.yml
  - .github/workflows/eval-security.yml
  - .github/workflows/eval-scorecard.yml
  - .github/workflows/eval-fairness.yml
  - .github/workflows/eval-hallucination.yml
  - .github/workflows/eval-ttft-live.yml
  - .github/workflows/agentsmith-gates.yml
  - .github/actions/**
  - .githooks/process-gate
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - .cursorrules
  - scripts/**
  - runtime/**
  - fixtures/**
---
# No copy of AgentSmith (AgentSmith 3.0.0, vendoring retired)

A governance-only change: how AgentSmith governs this repository. Nothing of its core function changes,
and the core stays frozen. AgentSmith 3.0.0 retires vendoring: a tenant holds no copy of AgentSmith and
asks the providers `providers.json` declares, through the pinned setup step in CI. This repository was
built when the machine-wide hook vendored AgentSmith into it, and still carries that copy and runs parts
of it by path. The owner asked for the move on 2026-10-15.

## Problem

Measured on `main` (`867dadd`), 2026-10-15, with `verify_system.py --governed` from AgentSmith 3.0.0:

- **104 tracked files are copies of AgentSmith's code**, which 3.0.0 neither refreshes nor runs:
  - `scripts/` (43);
  - `runtime/` (50);
  - the seven `fixtures/*_base.json`, AgentSmith's base datasets;
  - the four composite actions under `.github/actions/`.

  Four more files under `scripts/` and `runtime/` are vendoring leftovers too:
  - the two `ruff.toml` the hook wrote for those directories;
  - `scripts/sync-portal-history.py`, retired from AgentSmith in 2.4.0 and no longer called here;
  - `scripts/security/schemas/risk_register.schema.json`, which AgentSmith dropped in 2.3.0.
- **The copy is still run by path:**
  - both CD smoke steps run `python3 scripts/run-evals.py --fail-below 0.75|0.80`;
  - CI's graph step runs `python3 scripts/map_codebase.py` (warn-only);
  - CI's health step runs `python3 scripts/verify_system.py || true`;
  - `eval-ttft-live.yml` runs `scripts/verify_ttft.py`;
  - every CD job takes `uses: ./.github/actions/*` from the copy.
- **Nothing of the application imports the copy.** No file under `apps/`, `services/` or `main.py`
  imports `runtime`, so it goes without an application change.
- **The launcher still prefers a vendored gate** (`.githooks/process-gate`, 2.4.0): when no provider
  is installed it runs `scripts/process_gate.py`. `agentsmith sync` (3.0.0) marks it stale.
- **The declaration still says 2.x:**
  - `providers.json` pins the setup step `@v2.4.0`, with every port `"version": "^2"`;
  - `tenant.yaml`'s `framework.version` is `2.4.0`.

  `sync` does not rewrite a `providers.json` the repository edited, and this one declares its emitter
  and its eval warnings.

## Approach

**Commit 1 — onto the ports.**
- **CD smoke:** `bash .githooks/process-gate evals run --suite golden --fail-below 0.75` (staging) and
  `0.80` (production). The step's environment stays as it is.
  - `providers.json` declares golden's `not_gradable` and `no_verdict` warnings, so a run with no
    gradable data warns, visibly, where `run-evals.py` produced a score that was not this application's. That is the
    outcome the evals move (C6) chose.
  - A graded score below the floor fails the step, as before.
  - **Today it grades nothing.** `.agent-rfc/fixtures/golden_evals.json` holds three base cases with
    no `actual_output`, so the suite is `not_gradable` and the smoke warns (run locally, 2026-10-15).
    The vendored `run-evals.py` did produce a score for them, but not this application's: lacking an
    output, it generated one with AgentSmith's own generic pipeline and judged that, a result its own
    warning calls "not meaningful". So the floor never had teeth here. The port says so instead of
    producing a number, until this repository commits golden cases with the outputs its application
    produced. That is content, the owner's. Neither CD job has run recently: production was skipped on every run since 2026-10-07,
    and staging has no recent run.
- **CD actions** are referenced at the provider:
  `uses: bobbyaqlaar/AgentSmith/.github/actions/<name>@v3.0.0`.
- **CD's own Python setup and its "framework dependencies" install go.** They served only the scripts
  run by path. The AgentSmith 3.0.0 CD template has neither.
- **CI:**
  - the graph step becomes `bash .githooks/process-gate kg check`, asked of the declared provider;
  - the provider's setup step goes first in the job, after checkout and before its own setup-python,
    as the templates place it;
  - with no committed graph yet, `kg check` passes and says so;
  - the informational health step goes.
- **`eval-ttft-live.yml` goes.** It runs `verify_ttft.py` by path and has no port yet. The owner chose
  on 2026-10-13 to drop the TTFT template, with an evals-port suite for it on AgentSmith's backlog.
- **One release everywhere:**
  - the setup step `@v3.0.0` in every workflow and in `providers.json`;
  - every port `"version": "^3"`;
  - `framework.version: "3.0.0"`;
  - the rule files re-rendered by the provider;
  - `agentsmith sync` writes the 3.0.0 launcher.

**Commit 2 — the copy goes.** The 104 files `verify_system --governed` names, and the four leftovers:
`scripts/`, `runtime/`, the seven fixtures and `.github/actions/` leave whole. Nothing outside them refers
to them after commit 1. `process-gates.json` keeps gating `scripts/**`, `runtime/**` and `fixtures/**`,
so anything later written there is this repository's own code and needs a design.

**Not done, and why:**
- **AgentSmith's other provisioning gaps** (`.cursor/hooks.json`, a committed graph, `docs/DESIGN.md`,
  `docs/REVIEW_LOG.md`, a `registry`) predate 3.0.0 and are not what this move changes.
- **The application** — frozen.

## Pillars

- P1 applies — `.agent-rfc/designs/agentsmith-3.md` records the measured coupling before the change.
- P2 n/a — no application code; workflows, declarations, and the deletion of a copy nothing imports.
- P3 n/a — no traced code changes.
- P4 applies — `.github/workflows/cd-staging.yml` and `cd-production.yml` keep their smoke floors through the evals port, which fails below them; `.github/workflows/ci-python-fastapi.yml` asks `kg check`; AgentSmith's own tests and conformance hold both ports.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring changes; the security port's `"emitter": "none"` stays.
- P9 n/a — no orchestration.
- P10 n/a — no routing change.
- P11 n/a — no untrusted input.
- P12 applies — `.github/workflows/cd-staging.yml` and `cd-production.yml` pass the same secrets by name to the steps that need them; no secret is committed, and the composite actions now come from the provider's tag, not a copy here.
- P13 applies — `.githooks/process-gate` no longer prefers a vendored `scripts/process_gate.py`; the gate is the declared provider's, and `.agenticframework/process-gates.json` keeps gating the emptied paths.
- P14 applies — `fixtures/*_base.json` (AgentSmith's base datasets) leave; this repository's own data under `data/` is untouched.
- P15 applies — `.github/workflows/cd-staging.yml`'s smoke step warns, visibly, when the golden suite cannot be graded, instead of scoring output this application did not produce.
- P16 applies — every step that changes asks a provider pinned `@v3.0.0`; reverting this pull request restores the copy and the by-path steps together.

## Deviations

none

## Dependencies

none

## Levers

- `implemented-not-invoked` — the copy is not run after commit 1; commit 2 removes it.
- `no-redundant-artifacts` — CD's Python setup and dependency install go with the scripts they served.
- `declared-vs-enforced` — `providers.json` says `^3` and `@v3.0.0`, which is what CI installs.
- `failure-mode-visibility` — an ungradable smoke warns instead of passing on a score of the wrong system.
