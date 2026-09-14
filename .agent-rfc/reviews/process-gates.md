# Review — adopt AgentSmith's process gates

Design: `.agent-rfc/designs/process-gates.md`. Reviewed against this repo's
`docs/review-levers.md`.

Built evidence: in this clone, `session-start` states the rules and names the
active design; `pre-edit` denies `services/api/main.py` (no design covers it)
and allows `scripts/process_gate.py` (this design does); the vendored copies of
`scripts/process_gate.py` and `.githooks/process-gate` are byte-identical to
AgentSmith's; `ruff check .` and `ruff format --check .` report nothing for the
vendored script (excluded via `scripts/ruff.toml`); the workflow still parses,
with `process-gates` as its first job.

## Pass 1 — findings: 1

- `docs-match-behaviour` — `design_checklist` is `@framework/…`, and in a
  vendored repo `@framework/` resolves beside the running script — this repo,
  which has no checklist. Harmless here (the checklist path is only shown in
  messages, and the message names the AgentSmith checkout or
  `~/.agent-framework`), but AgentSmith's `docs/process-gates.md` said
  `@framework/` always means the framework. A vendored tenant pointing
  `levers_doc` at `@framework/` would find no levers and reject every design.
  Fixed upstream: the doc now restricts `@framework/` to installed-mode tenants
  for anything that is read. This repo's `levers_doc` is its own file.

## Pass 2 — findings: 0

Re-read the config against the tree (`git ls-files` top level: `apps/`,
`services/`, `runtime/`, `scripts/`, `infra/`, `fixtures/` gated; `data/`,
`docs/`, `ReferenceDocs/` not), the settings hooks against AgentSmith's, and the
CI job against AgentSmith's `process-gates` job. The commit that lands this is
itself checked by the hook it installs.
