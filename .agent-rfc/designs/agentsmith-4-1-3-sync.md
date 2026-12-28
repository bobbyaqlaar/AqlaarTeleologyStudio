---
status: active
scope:
  - .github/workflows/*.yml
  - .agenticframework/providers.json
  - .agenticframework/scaffold.json
  - .githooks/*
  - services/api/tests/test_ci_workflow_refs.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - CLAUDE.md
  - AGENTS.md
  - GEMINI.md
  - .cursorrules
  - .github/copilot-instructions.md
  - .agents/skills/*/skill.md
  - docs/review-levers.md
---
# AgentSmith 4.1.2 → 4.1.3 (burn-down s71)

## Problem

AgentSmith released **v4.1.3** on 2026-12-29 (tag `v4.1.3` → commit
`4d93a70`, read in the local AgentSmith checkout and with
`gh api repos/bobbyaqlaar/AgentSmithPvt/git/refs/tags/v4.1.3`). The owner
decided on 2026-12-28 to move every local tenant to it, this one included.
This machine's install is already 4.1.3 (`agentsmith version`), so the hooks
here run 4.1.3 while CI and `providers.json` still name 4.1.2.

What this repository holds, measured on `origin/main` `8e17820`:

- **16 `uses:` lines** in 8 workflows run AgentSmith's actions by remote
  reference, all `bobbyaqlaar/AgentSmith/.github/actions/<action>@v4.1.2`.
  `bobbyaqlaar/AgentSmith` is the old public name; the provider now lives in
  `bobbyaqlaar/AgentSmithPvt`.
- `.agenticframework/providers.json` `gate.setup` names the same old path at
  `v4.1.2`; every port's range is `^4`.
- CHANGELOG 4.1.x row, the 4.1.3 clause: every workflow AgentSmith writes
  checks the provider out of `bobbyaqlaar/AgentSmithPvt` at the pinned
  release, with the `AGENTSMITH_READ_TOKEN` repository secret (Contents: read)
  whenever that repository is private; `gate.setup` names `AgentSmithPvt`;
  `tenant init`'s CI and CD workflows are not refreshed by `sync`; a graph
  written by an earlier release fails `kg check` once.
- **`agentsmith sync`, planned without writing** (`sync.plan_sync`): stale are
  the hooks `commit-msg` and `process-gate`, and seven rule files
  (`.cursorrules`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`,
  `.github/copilot-instructions.md`, `.agents/skills/efficiency_stack/skill.md`,
  `.agents/skills/trust_boundaries/skill.md`). **Not** the gates workflow and
  **not** `providers.json`: neither is in `.agenticframework/scaffold.json`'s
  file list, so `ownership()` calls them the tenant's and leaves them silently.
  So in this repository every workflow and the declaration move by hand.

## Approach

1. **`agentsmith sync --yes`** — the provider's own route for what it owns:
   the two hooks, the seven rule files, the scaffold record, and the graph it
   redraws. Every changed rule line is read before commit (P11).
2. **Workflows, through the provider's own renderer.** AgentSmith 4.1.3 no
   longer runs its actions by remote reference: `adopt.render_provider` puts an
   `actions/checkout` of `bobbyaqlaar/AgentSmithPvt` at the release into
   `.agentsmith-provider` (token `secrets.AGENTSMITH_READ_TOKEN || github.token`),
   keeps it out of the tenant's tree, and rewrites each AgentSmith `uses:` to
   `./.agentsmith-provider/.github/actions/<action>`. A bare `uses:` edit to
   `bobbyaqlaar/AgentSmithPvt/…@v4.1.3` is the other option the changelog
   allows; it is rejected because a private repository's action cannot be
   `uses:`-ed remotely by another repository without an access setting on the
   provider, whereas the checkout route works public or private — the route
   AgentSmith itself writes (`use-existing-apis`).
   - `agentsmith-gates.yml` is AgentSmith's own template: rendered whole from
     the 4.1.3 template, exactly what `sync` would write if it owned the file.
     Measured difference from the current file besides the provider steps: one
     line, `runs-on: ${{ vars.AGENTSMITH_RUNNER || 'ubuntu-latest' }}` (the
     default is unchanged).
   - The other seven (two CD, the Python CI, four eval) are this repository's
     own edits of `tenant init`'s output and keep every byte of their own: the
     only transformation is `@v4.1.2` → `AgentSmithPvt@v4.1.3`, then
     `render_provider` over the file. Checked: in every job the tenant's own
     `actions/checkout` comes before the provider checkout, so its clean step
     cannot remove `.agentsmith-provider`.
3. **`providers.json`:** `gate.setup` →
   `bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@v4.1.3`, what
   `sync` writes for a declaration it owns. Ranges stay `^4`.
4. **`test_ci_workflow_refs.py`** (PB-135's guard) parses the old remote form,
   so after this change it would collect **0** pins and fail on its own floor.
   Rewritten for the new form, same property — one release everywhere:
   - no workflow line names `bobbyaqlaar/AgentSmith/…` or
     `bobbyaqlaar/AgentSmithPvt/…@` remotely;
   - every `./.agentsmith-provider/…` use sits in a job that checked out
     `bobbyaqlaar/AgentSmithPvt` at `providers.json`'s release, with the read
     token, before it;
   - floors: at least 8 provider checkouts and 16 provider uses.
   The deploy test's `steps.index("gcp-auth@")` names the old form too and
   becomes `"actions/gcp-auth"`. `test_every_called_workflow_exists` (every
   local `uses: ./…` must exist in this checkout) now meets the provider's
   paths, which exist only after the in-job checkout: it skips exactly the
   `./.agentsmith-provider/` prefix, which the pin test covers (checkout in the
   same job, before the use), and asserts both halves collected something, so
   the exemption cannot swallow the guard.
5. **`.dockerignore`:** `.agentsmith-provider/` added to the root file, so a
   root-context image build in CI can never carry the provider's (private)
   source. Measured: no image does today — CD's `build-push-ghcr` uses its
   default root `Dockerfile`, which does not exist, so it skips, and the one
   `Dockerfile` (`services/api`) builds from that directory. Found by the
   sibling KycSentinel sync, which did the same.
6. **Knowledge graph:** regenerated by the provider (`sync` redraws it;
   `kg check` must then pass) and committed, as the changelog says.
7. **Run locally:** `process-gate kg check`, `rules check`, `ci` over the
   change; `cd apps/web && npm test`; the API suite.
   **Where the API suite runs.** On this base (`origin/main`) the DB-backed API
   tests write to the developer's `ots` Postgres and the shared Fuseki dataset —
   the isolation came with PB-155 and PB-163, two of the 6 commits kept out —
   and the owner cleaned 2,820 test engagements out of `ots` on 2026-12-28. So
   on this exact tree only the tests that touch no database run (DB URL pointed
   at a closed port, so the session fixture only warns), and the **full** suite
   runs on a scratch worktree of local `main` + this branch's diff, which has
   the per-run databases. No application file differs between the two trees
   in this change's scope.

### Not in this change

- **The 6 unpushed commits on local `main`** (`747bdb6..47a641b`): the owner
  chose (2026-12-29) to keep them out; this branch is cut from `origin/main`.
- **No backlog, burn-down or handoff row** here: those files are also edited by
  the 6 local commits, and a row on this branch would conflict with them. The
  s71 step is tracked in AgentSmith's burn-down.
- **The `AGENTSMITH_READ_TOKEN` secret** is the owner's step. Measured today
  `bobbyaqlaar/AgentSmithPvt` is **public**, so the checkout works with
  `github.token`; the secret is needed the moment it goes private.
- Nothing pushed.

## Invariants

- I1 — every AgentSmith action a workflow runs comes from one provider checkout per job of `bobbyaqlaar/AgentSmithPvt` at the release `providers.json` declares, and no workflow names AgentSmith remotely
  - oracle: `test_every_agentsmith_pin_is_the_declared_release`, a text scan sharing no code with `render_provider`
  - cases: the 9 real workflows; mutations — a checkout ref left at `v4.1.2`, a remote `uses:` put back, a provider use in a job without the checkout, `gate.setup` on the old repository, a checkout without the token
  - enforcement: the API suite, run by `ci-python-fastapi.yml`

## Pillars

- P1 applies — owner-decided sync (2026-12-28, s71); this record is written before any gated file changes; base chosen by the owner (`origin/main`).
- P2 applies — the provider's own `sync` and `render_provider` write everything generated; no package added; the hand-written parts are one `providers.json` value and one test.
- P3 n/a — no execution path or LLM call in the application; CI steps only.
- P4 applies — the rewritten guard is red before (old `gate.setup`, then the old remote `uses:`), green after, and red on each of 9 mutations in I1; the deploy test's anchor updated; web suite and DB-free API tests on this tree, full API suite on local `main` + this diff (step 6).
- P7 applies — workflow YAML only through the renderer; the test text-scans like its neighbours (no PyYAML); ruff check and format.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 applies — the rule files are agent instructions: every changed line read before commit and summarised in the review.
- P12 applies — the provider's private source is kept out of any image build context (`.dockerignore`); the provider checkout reads `secrets.AGENTSMITH_READ_TOKEN` by name, with `persist-credentials: false`; no value is written anywhere; setting the secret is the owner's.
- P13 applies — no check weakened: the guard keeps its property and its floors (16 uses), adds the checkout and token conditions; `kg check` passes by committing the provider's graph, not by changing what it compares.
- P14 applies — `knowledge_graph.json` regenerated by the provider in this change; the scaffold record rewritten by `sync`.
- P15 applies — a workflow that only renders is not a CI verdict: GitHub has not run 4.1.3 here until a run is read after the push (CI is also blocked by billing since 2026-12-28).
- P16 n/a — no fallback or repair path.

## Deviations

none

## Dependencies

- `bobbyaqlaar/AgentSmith` actions `@v4.1.2` → `bobbyaqlaar/AgentSmithPvt` checked out at `v4.1.3`: `setup-agentsmith`, `gcp-auth`, `build-push-ghcr`, `deploy-placeholder`, `rollback-notify`. Transitively `setup-agentsmith@v4.1.3` installs `scripts/requirements-gate.txt` at that release. `actions/checkout@v4` is used for the provider (already used by every job). No package added to this repository.

## Levers

- `use-existing-apis` — `sync` and `render_provider` write every generated byte; the bare `uses:` edit was considered and rejected for a stated reason.
- `run-the-gates-ci-lists` — `kg check`, `rules check` and `ci` run locally as the gates workflow runs them.
- `pin-unremovable-duplicates` — one release in 9 workflows and `providers.json`; the guard parses them all.
- `check-that-fires-on-everything` — the guard's floors (8 checkouts, 16 uses).
- `two-owners-two-cadences` — every action input used here checked at v4.1.3.
- `environment-parity` — local hooks and CI both on 4.1.3 after this change.
- `ambiguous-signals` — no CI run on 4.1.3 is claimed until one is read.
