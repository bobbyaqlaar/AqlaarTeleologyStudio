---
status: done
scope:
  - .github/workflows/agentsmith-gates.yml
  - .github/workflows/ci-python-fastapi.yml
  - .agenticframework/process-gates.json
  - .agenticframework/tenant.yaml
  - .cursorrules
  - .github/copilot-instructions.md
  - .agents/skills/**
---
# Onto AgentSmith 2.1.0's contracts: the gate and the rules by their providers

A governance-only change: how AgentSmith governs this repository, nothing of its core function,
which stays frozen. AgentSmith v2.1.0 (2026-10-05) publishes the gate (C1/C2) and rules (C4)
contracts; the `agentsmith sync` commit before this one moved the hooks and the declaration (gate
contract 3, a `rules` port, `"provider"` documents). This change moves CI and the rule files.

## Problem

Measured on `main`, 2026-10-06:

- **CI runs framework code this repository holds.** `ci-python-fastapi.yml`'s "Process gates" job
  runs the vendored `scripts/process_gate.py`, and its "IDE config drift check" runs the vendored
  `scripts/generate-ide-config.py` — warn-only.
- **The rule files are generated and hand-edited.** `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`,
  `.cursorrules` and `.github/copilot-instructions.md` carry this repository's own notes typed into
  generated text: where its design records live, its two test surfaces, and instructions to run the
  vendored knowledge-graph scripts. A regeneration deletes them; the rules provider's check reports
  all 11 rule files drifted.
- **The declaration lacks what the rules say**: `tenant.yaml` names no owner (the files said
  `bobbyaqlaar@gmail.com` only because a generator was passed it) and says framework `1.3.0`.

## Approach

- **CI asks the declared providers.** `.github/workflows/agentsmith-gates.yml` is AgentSmith's
  template with the setup step `bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@v2.1.0`: the
  gate's `ci` event, then the rules check — blocking. Its job keeps the name "Process gates (design +
  review)". The vendored-script gate job and the warn-only drift step go from
  `ci-python-fastapi.yml`.
- **This repository's notes move into its declaration** (`process-gates.json` `extends`), the
  version this repository's own uncommitted governance work had already written: two test surfaces
  (`test_command`, and a note naming `docs/review-levers.md` § Repo gates), and that the design
  record the gate enforces is `.agent-rfc/designs/<slug>.md`. The notes about the vendored
  knowledge-graph scripts are not carried: the rendered rules name `agentsmith gate kg` instead.
- **`tenant.yaml`** declares the owner and framework `2.1.0`.
- **The rule files are rendered** by the declared rules provider (`agentsmith rules render --write`)
  from that declaration; the check then reports all 11 current.

**Deliberately not done:** refreshing the vendored `scripts/`, `runtime/` and fixtures — the gate and
the rules no longer read them, and they leave at AgentSmith's C9; the security and eval workflows'
script calls (C6, C7); anything in the uncommitted template work in the main working tree, which this
change was made apart from (a separate worktree from `main`).

## Pillars

- P1 applies — `.agent-rfc/designs/governance-v2-1-0.md` records the measurements and the plan; the owner directed moving OTS onto the contracts on 2026-10-06.
- P2 applies — `.github/workflows/agentsmith-gates.yml` is AgentSmith's template with its setup reference filled; the rule files are rendered by the provider, not edited.
- P3 n/a — no traced code changes.
- P4 applies — `.github/workflows/agentsmith-gates.yml` runs the rules check blocking, where `ci-python-fastapi.yml` ran a warn-only drift step; the gate's `ci` event runs over every pushed commit as before.
- P7 n/a — no application code.
- P8 n/a — no telemetry wiring changes here (the template spans moved earlier, in the uncommitted template work).
- P9 n/a — no orchestration.
- P10 n/a — no model calls.
- P11 n/a — no untrusted input.
- P12 applies — `.github/workflows/agentsmith-gates.yml` reads the portal URL and token by secret name only.
- P13 applies — `.github/workflows/ci-python-fastapi.yml` loses a gate job and a warn-only step; `.github/workflows/agentsmith-gates.yml` adds the same gate through the declared provider and makes the rule-file check blocking — nothing is weakened.
- P14 n/a — no fixtures change.
- P15 applies — `.github/workflows/agentsmith-gates.yml`'s rules check fails on drift or on a provider that gives no answer, and says which.
- P16 n/a — no fallback path.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the gate and rules CI runs are the providers the declaration names, at the release it pins.
- `single-source-of-truth` — this repository's notes live once, in its declaration, not typed into five generated files.
