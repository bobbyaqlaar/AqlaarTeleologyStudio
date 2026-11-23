---
status: active
scope:
  - .agenticframework/**
  - .githooks/**
  - .claude/settings.json
  - .cursor/hooks.json
  - .gemini/settings.json
  - .codex/hooks.json
  - .agents/**
  - .github/hooks/**
  - .github/workflows/**
  - .github/copilot-instructions.md
  - scripts/**
  - templates/**
  - services/api/tests/test_template_models.py
---
# Governance enforcement: OTS tenant side

Owner decisions: `docs/PRODUCT_BACKLOG.md` § "PB-104 scope" (2026-09-15).
Framework design (mechanisms built so far): AgentSmith `.agent-rfc/designs/governance-enforcement.md`, slice G1 — **done and vendored here**. **Owner decision 2026-09-17: no further AgentSmith work.** G2–G7 are paused, so this note keeps only what OTS can do with the gate as vendored, and each step says what it gives up.
**Status: approved 2026-09-15.** T-D1 was approved by the owner in chat and will be re-recorded with `agentsmith approve` after G1. Gate hooks run in the framework environment (owner option B), and OTS CI installs it (`AGENTSMITH_PYTHON`).

## Problem

OTS is where the gaps showed up (see AgentSmith design § Problem).

Tenant-specific evidence:
- `templates/agent-rules.yaml` is absent, so CLAUDE.md / AGENTS.md / `.cursorrules` / GEMINI.md were hand-edited and the drift check says "skipped".
- Only Claude Code hooks are wired.
- CI governance steps pass on failure (`ci-python-fastapi.yml` lines 111, 128, 134).
- `main` CI is already red (PB-050 repo-wide ruff, PB-101 security posture placeholders).
- `.agent-rfc/fixtures/knowledge_graph.json` is untracked.
- Documents overlap:
  - two READMEs;
  - `CRITICAL_REVIEW_2026-08-14/16`;
  - `TODO-implementation-plan.md`;
  - `SPECS.md` + 22 specs + 31 plans + `.agent-rfc/designs`;
  - `OPERATIONS.md`;
  - reviews spread over `.agent-rfc/reviews`, the backlog's review sections and `review-levers-history.md`.
- `manual-test-script.md` doesn't cover the whole platform.

## Approach

Each OTS step lands immediately after its framework slice and is re-synced from AgentSmith, never hand-copied (`no-copy-paste`).

- **T1 (with G1)**
  - Vendor `templates/agent-rules.yaml` and `.agenticframework/governance.json`.
  - Tenant-specific rule text now hand-written in CLAUDE.md goes into `governance.json → extends`:
    - the two test surfaces;
    - the `scripts/` vendoring note;
    - the Repo gates pointer.
  - Regenerate every rule file and make drift blocking.
  - The active template designs gain `## Pillars`, `## Deviations: none` and `## Dependencies`, so they stay complete under the new gate.
- **T2 (partial, owner-approved 2026-09-17)** — hook configs for Cursor (`.cursor/hooks.json`), Antigravity (`.agents/hooks.json`), VS Code Copilot (`.github/hooks/`), Gemini CLI (`.gemini/settings.json`) and Codex (`.codex/hooks.json`), each calling `.githooks/process-gate`:
  - **session start** — the rules, the pillars, the active designs. It reads no payload, so it needs no per-IDE adapter.
  - **turn end / stop** — the unreviewed-changes check, in each IDE's own shape (Cursor `followup_message`, Copilot `continue: false`, Gemini `AfterAgent`).
  - **Not** the pre-edit block: it reads `tool_input.file_path`, whose shape differs per IDE, and the adapters are framework work (G2). **Declared gap:** in those five IDEs an edit is caught at turn end, at commit and in CI — not before it is written. Claude Code keeps the edit gate.
- **T3 (partial)** — the bypass sweep, `pre-commit` and `pre-push` are framework work (G3) and are dropped. **Declared gap:** a commit made with `--no-verify`, or from a clone that never armed the hooks, is caught by CI after the push rather than refused before it.
  - Remove `continue-on-error` / `|| true` from the governance steps (KG, IDE drift, `verify_system`, security harness).
  - CI stays red until PB-050 and PB-101 are closed. That is truthful (`gate-integrity`): PB-050 is fixable here; PB-101 needs the owner-authored security posture.
- **T4 (partial)** — commit `.agent-rfc/fixtures/knowledge_graph.json`, add a CI step that rebuilds it and fails when it is stale, and use it by hand to scope reviews. The impact query and the verified `KG query:` hash are framework work (G4) and are dropped.
- **T5 — deferred (owner, 2026-09-17).** Single-artifact consolidation waits until one design file and one review log are enforceable, rather than being adopted by convention while the gate enforces per-slice records. The plan, kept for when it returns:
  - **`docs/DESIGN.md`** is current state only:
    - `SPECS.md`;
    - the accepted content of `docs/superpowers/specs` + plans;
    - the template component model approach note;
    - `.agent-rfc/designs`;
    - `OPERATIONS.md`'s deployment architecture and runbooks.
  - **`docs/REVIEW_LOG.md`** is append-only, oldest first:
    - `CRITICAL_REVIEW_2026-08-14/16`;
    - `.agent-rfc/reviews/*`;
    - the backlog's "Review 2026-09-15", walkthrough and design-review sections (the backlog keeps only PB rows and a pointer);
    - `docs/review-levers-history.md`, which moves to AgentSmith's review log per the owner; OTS keeps a pointer entry.
  - **`README.md`** (root) gives a high-level view of every aspect, taking the setup summary from `OPERATIONS.md`. `docs/README.md` is retired.
  - **`docs/UserManual.md`** gains an Administrator/Operator section from `OPERATIONS.md`.
  - **Retired:** `docs/TODO-implementation-plan.md`, whose frozen content goes to the archive.
  - **Kept as they are:** `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`, and `docs/DemoScript.md` (git-ignored, launch video).
  - **Reference docs:** `docs/review-levers.md` (tenant lever set), `apps/web/AGENTS.md` / `CLAUDE.md` (Next.js package rules).
- **T6 — as OTS tests (owner, 2026-09-17), not framework checks.** `services/api/tests/test_repo_pillars.py` scans this repo and fails on a new violation:
  - **P7** — no `@dataclass` or `dataclasses` import in first-party packages (`services/**`; the vendored `scripts/` and `runtime/` are AgentSmith's);
  - **P7** — FastAPI route handlers are `async def`;
  - **P3** — every Typer command and every write entrypoint (`save_*`, `delete_*`, `import_*`, `project`) runs inside a span helper;
  - **P10** — no direct provider SDK call outside the runtime gateway.

  Each check carries an **allowlist that can only shrink**: it lists today's violations against PB-102 (dataclasses) and PB-103 (tracing, LLM routing), and a test fails if an entry is added, or if an allowlisted file no longer violates anything. That is Deviation T-D1 — old code burns down, new code is blocked.
  `services/api/tests/test_template_models.py`'s AST scan folds into this file, so there is one scanner rather than two.
- **T7**
  - `verify_system.py --governed` is dropped — framework work (G7).
  - `docs/manual-test-script.md` is rewritten to cover the full platform: every route in `apps/web/app`, the business flow through both review gates and exports, each role, connectors/evidence, templates, error and empty states, and both presentation modes.
  - A check maps every route under `apps/web/app` (16 today) to a script step, so a new screen with no test step fails.

## Pillars

- P1 applies — this note plus the framework design come before any change.
- P2 applies — no new dependencies.
- P3 applies — gate hooks emit spooled `agent.gate.*` spans (framework G1, vendored); OTS CI ships them only when an OTLP endpoint secret is set. T6's tracing check keeps new OTS code inside a span.
- P4 applies — framework tests cover the vendored mechanisms; OTS adds `test_repo_pillars.py` (T6) and the route-coverage check (T7), each proven able to fail.
- P5 applies — hooks append to `.agent-history.log`.
- P6 applies.
- P7 **deviation T-D1**.
- P8, P9, P10 n/a.
- P11 applies — hook payloads are data.
- P12 applies — no credentials; the PB-101 posture is owner-authored, not agent-authored.
- P13 applies — CI made truthful and red rather than green by exemption.
- P14 applies — the template golden fixtures are unchanged.
- P15 applies — "drift check skipped" becomes a failure.
- P16 applies.

## Deviations

- T-D1 — P7 and P3 — existing dataclasses outside the template model and uninstrumented OTS paths aren't fixed in this change. They are allowlisted, shrink-only, against PB-102 (dataclasses) and PB-103 (OTel for API, agents and ingest), so new code is blocked while old code burns down. Approval: owner, chat, 2026-09-15; to be re-recorded after G1.

## Dependencies

- None.

## Levers

- `declared-vs-enforced` — the hand-edited rule files become generated and drift-blocked.
- `no-redundant-artifacts` — the T5 consolidation.
- `docs-match-behaviour` — CLAUDE.md stops saying `docs/superpowers` is authoritative while the gate enforces something else.
- `gate-integrity` — non-blocking governance steps are removed; red is reported as red.
- `run-the-gates-ci-lists` — the local gate runner reads the workflow.
- `backlog-discipline` — PB rows keep the triggers; review prose moves to the review log.
- `small-verified-slices` — T1…T7 follow G1…G7.
