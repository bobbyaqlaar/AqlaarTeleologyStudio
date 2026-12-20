---
status: active
scope:
  - .github/workflows/*.yml
  - .agenticframework/providers.json
  - services/api/tests/test_ci_workflow_refs.py
  - AGENTS.md
  - .cursorrules
  - GEMINI.md
  - .agents/skills/observability/skill.md
  - .agents/skills/trust_boundaries/skill.md
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-135 — CI pins an AgentSmith release that does not exist

## Problem

`main` was first pushed on 2026-12-20 (`2a84204..35bf1c7`, at the owner's
word). Of the three workflows GitHub ran on that push, measured with
`gh run list` / `gh run view`:

| Workflow | Result |
|----------|--------|
| CI: Web (apps/web) | **success**, 1m39s |
| CI: Python/FastAPI Guardrails (run 50597134110) | **failure**, every job at "Set up job", 2–3s |
| AgentSmith gates (run 50597133965) | **failure**, 11s |

Each failing job's annotation: ``Unable to resolve action
`bobbyaqlaar/agentsmith@v3.0.0`, unable to find version `v3.0.0` ``.
`gh api repos/bobbyaqlaar/AgentSmith/git/refs/tags` lists **one** tag,
`refs/tags/v4.1.2`. So nothing this repository's CI gates — ruff, `kg check`,
the RFC gate, the API suite, the evals, security — has run on GitHub, and
cannot until the pin names a release that exists.

Every AgentSmith reference in `.github/` (`grep -rhoE`): **16** `uses:` lines
across 8 workflow files, all `@v3.0.0` — `setup-agentsmith` ×8, `gcp-auth`,
`build-push-ghcr`, `deploy-placeholder`, `rollback-notify` ×2 each (the two CD
workflows). `.agenticframework/providers.json` declares the same
`setup-agentsmith@v3.0.0` and `"version": "^3"` on all four ports. This is plan
open question 9 ("`^3` and `@v3.0.0`; the installed CLI is 4.0.1 — intended, or
drift?"); **the owner answered on 2026-12-20: repin to v4.1.2.**

## Approach

1. **Repin all 16 `uses:` to `@v4.1.2`** and `providers.json`'s `gate.setup`
   with them; every port's `"version"` `^3` → `^4`, so the declaration says what
   the repository runs (the 3.0.x changelog row: no provider enforces the
   range).
2. **Not `agentsmith sync`**, the framework's own route for moving a pin
   (`use-existing-apis` considered): `sync` pins
   `v` + the local CLI's version (`agentsmith/adopt.py:439-443`), which is
   `v4.0.1` here — also not a tag — and it rewrites the workflow files from
   templates, which would overwrite this repository's own edits to them (S4,
   S5, PB-120). A ref-only edit is the smaller, reviewable change.
3. **Compatibility, checked against v4.1.2 itself** (`gh api …/contents/…?ref=v4.1.2`):
   - `setup-agentsmith` takes no inputs, as before;
   - `gcp-auth` (`workload_identity_provider`, `service_account`,
     `credentials_json`), `build-push-ghcr` (output `image_ref`, read at
     `cd-*.yml:99`), `deploy-placeholder` (`deploy_command`,
     `environment_label`), `rollback-notify` (`slack_webhook_url`,
     `teams_webhook_url`, `rollback_command`, `environment_label`,
     `failure_context`, the one required input): every input and output this
     repository uses exists;
   - the CHANGELOG's compatibility matrix: 4.0.x — "a repository that only
     uses the gates and CI steps changes nothing but its pin" (its one
     exception, `agentsmith-sync.yml`, is not in this repository); 4.1.x — "no
     released version changes".
4. **Test, in `services/api/tests/test_ci_workflow_refs.py`:** every
   `bobbyaqlaar/AgentSmith/…@<ref>` in `.github/workflows/` names the **same**
   ref as `providers.json`'s `gate.setup`, and every port's `"version"` caret
   major equals that ref's major. Must collect at least 16 pins
   (`check-that-fires-on-everything`). This guards the repin's consistency —
   17 places, one release — not the tag's existence, which only GitHub can
   answer: a test that calls the network would be a test that fails offline.
   The existence was measured (`gh api`) and is recorded here.

5. **The rule files the rules provider renders**, found while running the
   `AgentSmith gates` workflow's second step locally: `bash .githooks/process-gate
   rules check` reports **5 of 11 drifted** (`.cursorrules`, `AGENTS.md`,
   `GEMINI.md`, `.agents/skills/observability/skill.md`,
   `.agents/skills/trust_boundaries/skill.md`). Measured **with this change
   stashed**: the same 5, so the repin did not cause it. Rendered in a scratch
   worktree (`agentsmith rules render --write`), the drift is **11 lines, and
   every one is the 4.0 rename `runtime/` → `agentsmith/`** — after normalising
   that prefix no line differs. It is the same 4.x move, and CI's `rules check`
   would fail without it, so it is rendered here by the provider's own command
   (`use-existing-apis`), not hand-edited. Last rendered `53cc912`, 2026-10-15.

### Not done, and the risk taken

- **CI will run AgentSmith 4.1.2; this machine's hooks run 4.0.1.** 4.1.1
  extended the MCP drift check in `process_gate.py` to every tenant, so CI may
  check something local hooks do not. Installing 4.1.2 here, or fetching and
  running it, is not part of this row; the first GitHub run after the next push
  is the measurement. Recorded in the handoff.
- **Not pushed.** The owner approved one push; this commit waits for another.
- The comments "AgentSmith 3.0.0: no copy of AgentSmith is kept here"
  (`cd-*.yml:59/55`) describe the release that retired vendoring and stay true.

## Pillars

- P1 applies — owner-approved row (2026-12-20); this record precedes the edit; every path is checked with `pg._any(path, pg.design_scope(text))` first.
- P2 applies — no package added; a version move of an external CI dependency, reviewed input by input above. `agentsmith sync` considered and rejected (step 2).
- P3 n/a — no execution path or LLM call added.
- P4 applies — the test is shown red on a partial repin (providers.json moved, workflows not; then one workflow left behind) and green when all 17 agree; every assertion mutated to demand something false, each confirmed by sha256 and restored.
- P7 applies — workflow YAML edited ref-only; the test text-scans like its neighbours (no PyYAML: not in `requirements.txt`); ruff check and format.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 applies — the rule files are agent instructions; the render's diff was read in full before writing (11 lines, a path rename only), and nothing else in them changes.
- P12 n/a — no credential touched; the CD steps' `secrets.*` inputs are unchanged.
- P13 applies — no check is weakened; the gates that never ran on GitHub become able to run. The 4.0.1 / 4.1.2 split between local and CI is declared above, not hidden.
- P14 applies — the KG fixture rebuilt and committed if it moves; review-levers' CI row and the handoff updated with the measured run results.
- P15 applies — a CI run that "fails at set up" is not a gate verdict; until a run on the new pin is read, no row says CI is green for the API, gates or evals.
- P16 n/a — no fallback or repair path.

## Deviations

none

## Dependencies

- `bobbyaqlaar/AgentSmith` GitHub actions, `v3.0.0` → `v4.1.2`: `setup-agentsmith`, `gcp-auth`, `build-push-ghcr`, `deploy-placeholder`, `rollback-notify`. Transitively, `setup-agentsmith@v4.1.2` installs `scripts/requirements-gate.txt` at that release and `actions/setup-python@v5` (unchanged action, as before).

## Levers

- `gate-integrity` — every Python, gate, eval and security check in CI had no reachable run; the pin is what made them unable to fail or pass.
- `run-the-gates-ci-lists` — the failure was read from GitHub's own runs, not assumed.
- `pin-unremovable-duplicates` — one release named in 17 places; the test parses all of them against `providers.json`.
- `check-that-fires-on-everything` — the sweep must find at least 16 pins.
- `use-existing-apis` — `agentsmith sync` considered; rejected for a measured reason.
- `two-owners-two-cadences` — AgentSmith ships on its own cadence; the inputs and outputs used here were checked at the new release.
- `environment-parity` — local 4.0.1 vs CI 4.1.2, declared.
- `docs-match-behaviour` — providers.json's range says what runs; the rule files name the 4.x module paths; plan Q9 answered; levers' CI row and the handoff.
