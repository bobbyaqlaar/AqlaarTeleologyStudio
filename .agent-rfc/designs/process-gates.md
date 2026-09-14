---
status: active
scope:
  - .agenticframework/process-gates.json
  - .githooks/**
  - .claude/settings.json
  - scripts/process_gate.py
  - scripts/ruff.toml
  - .github/workflows/ci-python-fastapi.yml
---
# Adopt AgentSmith's process gates in this repository

## Problem

This repo carries `docs/review-levers.md` — inherited from AgentSmith and
extended here — but nothing makes a change consult it before or after it is
built. AgentSmith found the same gap in itself on 2026-09-14 (its
`.agent-rfc/designs/process-gates.md`): written checklists were skipped because
nothing put them in context and nothing checked. Its process gates now enforce
design-before-code and review-before-merge, and are configurable per repository
(`.agent-rfc/designs/process-gates-tenants.md` there).

## Approach

Adopt them as a vendored tenant, following AgentSmith's `docs/process-gates.md`
§ Rolling out to a tenant:

- **Config** `.agenticframework/process-gates.json`. Gated: `apps/`,
  `services/`, `runtime/`, `scripts/`, `infra/`, `fixtures/`, `.github/`,
  `.githooks/`, `.agenticframework/`, `main.py`, `pyproject.toml`, `uv.lock`,
  `docker-compose.yml`, `.python-version`, `.env.example`,
  `.claude/settings.json`. Not gated: Markdown, `.agent-rfc/`, `docs/`,
  `ReferenceDocs/`, `data/`, `node_modules/`. Levers: this repo's own
  `docs/review-levers.md`; design checklist: `@framework/` (this repo has none).
  No CHANGELOG rule — this repo keeps no changelog.
- **Script** `scripts/process_gate.py`, vendored like the rest of `scripts/`,
  and listed in `scripts/ruff.toml`'s excludes so it stays out of this repo's
  lint gate (the file `ai-stack-upgrade` regenerates).
- **Hooks** `.githooks/commit-msg` and `.githooks/process-gate` copied verbatim
  from AgentSmith; `.claude/settings.json` gets the same three hooks. This clone
  had no git hooks installed, so arming `.githooks` replaces nothing.
- **CI** a `process-gates` job in `ci-python-fastapi.yml`, running the vendored
  script over each pushed range.

## Levers

- `declared-vs-enforced` — `docs/review-levers.md` is declared here and nothing read it; the gates are its reader.
- `one-catalog` — what this repo gates lives in one file, which gates itself.
- `two-owners-two-cadences` — the vendored script and hooks are AgentSmith's; they move when this repo upgrades, not when AgentSmith changes.
- `implemented-not-invoked` — the CI job and the arming step are part of this change, and the first push runs the gate on this commit.
- `environment-parity` — CI runs the same script the local hook runs.
