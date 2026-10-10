---
status: done
scope:
  - .github/workflows/eval-security.yml
  - .github/workflows/ci-python-fastapi.yml
  - .github/workflows/cd-staging.yml
  - .github/workflows/cd-production.yml
  - .github/workflows/eval-scorecard.yml
  - .github/workflows/eval-fairness.yml
  - .github/workflows/eval-hallucination.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - fixtures/security/**
  - .cursorrules
---
# Security by its declared provider (AgentSmith 2.3.0, contract/security/v1)

A governance-only change: how AgentSmith governs this repository, nothing of its core function,
which stays frozen. AgentSmith 2.3.0 publishes the security contract: a repository's own security
pack, declared posture and telemetry wire, checked by the provider it declares. The `agentsmith
sync` commit before this one brought the 2.3.0 launcher (`process-gate security`). The owner asked
for the move on 2026-10-10.

## Problem

Measured on `main`, 2026-10-09/10:

- **CI runs AgentSmith's harness by path**, from this repository's vendored copy:
  `eval-security.yml` runs `python3 scripts/run-security-checks.py --mode ci --strict`, then
  `--mode smoke --evidence-pack`; `cd-staging.yml` and `cd-production.yml` run `python3
  scripts/verify_system.py --check-redaction`. The vendored `fixtures/security/` exists only for
  them.
- **The redaction step checks AgentSmith's redactor, not this repository.** It scrubs three strings
  with the vendored `runtime.trace_redactor`, which none of this repository's committed code uses —
  its spans live in the frozen template work, uncommitted.
- **The posture comes from the job**: `MODERATION_HOOK` from a repository variable, defaulting to
  `optional`; `tenant.yaml` declares no moderation mode and no security posture.
- **The security job is red on `main`, honestly**: SEC-RISK-001 (the risk register still holds the
  template's `RISK-EXAMPLE-001`) and SEC-AGENCY-001 (the agency manifest is the shipped placeholder).

Asked of AgentSmith's provider as this repository stands, `check` also fails SEC-PII-002 (no
emitter declared) and SEC-MOD-001 (no moderation mode declared); SEC-EVAL-001 reads a declared gap,
because `providers.json` already declares the golden suite's `not_gradable` a warning.

## Approach

- **Declare the port** in `providers.json`: `security` → `agentsmith security`, contract 1,
  `"emitter": "none"` — this repository's committed code exports no telemetry; when the template
  work's spans are committed, the declaration names their emitter instead.
- **Declare the moderation mode** in `tenant.yaml`: `moderation.mode: "optional"`, what the job ran
  by default — now a reviewed declaration rather than a repository variable.
- **`eval-security.yml` asks the declared provider** through the provider's CI setup step and the
  launcher — `process-gate security check --evidence-dir security-evidence` — and uploads the pack;
  the requirements install, the `strict` input (there is no non-strict mode) and the harness-by-path
  steps go. `ci-python-fastapi.yml` stops passing `strict`.
- **The CD redaction steps ask the provider** — `process-gate security redaction --environment
  staging|production` — after the setup step; with no emitter declared each answers not applicable
  and says so, instead of checking a redactor this repository does not run.
- **The vendored `fixtures/security/` goes**: after this, nothing that runs reads it.
- **One release everywhere**: the setup step `@v2.3.0` in every workflow and in `providers.json`,
  `framework.version: "2.3.0"`, the rule files re-rendered if the provider's render changed.

**Not done, and why:** SEC-RISK-001 and SEC-AGENCY-001 stay red. Writing this repository's risks and
which of its actions need a human is the owner's content, not governance wiring; the contract reports
them, it does not write them. The vendored `scripts/` and `runtime/` stay until vendoring is retired
(C9).

## Pillars

- P1 applies — `.agent-rfc/designs/security-contract.md` records the measured coupling and the controls that fail before the change.
- P2 n/a — no code; workflows and declarations.
- P3 n/a — no traced code changes.
- P4 applies — `.github/workflows/eval-security.yml` runs the provider's check, closed on anything but a pass; AgentSmith's contract tests hold the provider.
- P7 n/a — no application code.
- P8 applies — `.agenticframework/providers.json` declares that this repository emits no telemetry yet, so the redaction check says so instead of probing a redactor it does not run.
- P9 n/a — no orchestration.
- P10 n/a — no routing change.
- P11 n/a — no untrusted input.
- P12 n/a — no credential handling changes.
- P13 applies — `.github/workflows/eval-security.yml` fails on anything but the provider's pass; the posture is the declared one.
- P14 applies — `fixtures/security/` is removed with the last step that read it.
- P15 applies — `.agenticframework/providers.json` and `tenant.yaml` state the emitter and the moderation mode CI checks.
- P16 applies — `.agenticframework/providers.json` `"emitter": "none"` is the recorded route until the template work's telemetry is committed.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the moderation mode and the emitter are declared where the check reads them.
- `implemented-not-invoked` — the redaction step stops checking a redactor nothing here runs.
- `no-redundant-artifacts` — the vendored security fixtures go with the steps that read them.
