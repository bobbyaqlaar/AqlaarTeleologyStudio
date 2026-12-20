# Review — pb-135-agentsmith-pin

Design: `.agent-rfc/designs/pb-135-agentsmith-pin.md`

**Files:** `.agenticframework/providers.json`; eight workflows —
`agentsmith-gates.yml`, `cd-production.yml`, `cd-staging.yml`,
`ci-python-fastapi.yml`, `eval-fairness.yml`, `eval-hallucination.yml`,
`eval-scorecard.yml`, `eval-security.yml` (ref-only, 16 lines);
`services/api/tests/test_ci_workflow_refs.py`; the five rendered rule files
`AGENTS.md`, `.cursorrules`, `GEMINI.md`,
`.agents/skills/observability/skill.md`,
`.agents/skills/trust_boundaries/skill.md`; `docs/PRODUCT_BACKLOG.md`,
`docs/PRODUCT_ARCHIVE.md`, `docs/BURNDOWN.md`, `docs/review-levers.md`, the
plan, `handoff.md`, `.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))` before
its edit; the five rule files were added to the record's scope **before** they
were written (Pass 1 #1). `ci-web.yml` names no AgentSmith action and is
untouched. No web file changes, so no Next.js guide applies.

## Measurements

| What | Reading |
|------|---------|
| GitHub runs on the first push (`2a84204..35bf1c7`), `gh run list` | CI: Web **success**; CI: Python/FastAPI **failure** (every job at "Set up job"); AgentSmith gates **failure** |
| The failing jobs' annotation | ``Unable to resolve action `bobbyaqlaar/agentsmith@v3.0.0`, unable to find version `v3.0.0` `` |
| `gh api repos/bobbyaqlaar/AgentSmith/git/refs/tags` | one tag, `refs/tags/v4.1.2` |
| AgentSmith pins in `.github/` (`grep -rhoE`) | 16 `uses:`, all `@v3.0.0`, in 8 files |
| Each action at `v4.1.2` (`gh api …/contents/…?ref=v4.1.2`) | all five exist; every input used here is declared there; `build-push-ghcr` still outputs `image_ref` |
| `bash .githooks/process-gate ci --base 2a84204 --head 35bf1c7` (local 4.0.1, as the gates workflow runs it) | exit 0: 89 commits checked, 64 gated, every one with a resolving Design and same-commit Review |
| `bash .githooks/process-gate rules check`, before (this change stashed) | **5 of 11 drifted** |
| `agentsmith rules render --write` in a scratch worktree | 11 lines in those 5 files; after normalising `runtime/` ↔ `agentsmith/`, no line differs |
| `rules check` after | **11 current** |

## Pass 1 — findings: 2

Scope: the whole diff, against every group of `docs/review-levers.md`, plus a
local run of both steps the `AgentSmith gates` workflow runs.

1. **`run-the-gates-ci-lists`.** The design covered the pins only. Running the
   gates workflow's second step locally — `rules check` — showed 5 rule files
   drifted, which would have kept that workflow red after the repin.
   Measured as pre-existing (same 5 with this change stashed) and as the 4.0
   module rename and nothing else. Added to the record's scope and approach
   before the files were written; rendered by the provider, not by hand.
2. **`failure-mode-visibility`** — on the way to finding 1, a render run
   directly in the working tree did not finish (≈5 min, no file written) and
   was stopped by its PID. Its cause was **not measured**; the render that was
   used ran in a scratch worktree of `HEAD` (same provider, same inputs: the
   five files are untouched by any other change here) and the real tree was
   then checked by `rules check` (11 current). Recorded rather than guessed.

**Tests and mutations.** `test_every_agentsmith_pin_is_the_declared_release`
— green on the old, consistent `v3.0.0` (it checks agreement, not existence,
as the design says); **red on a partial repin** (providers.json at `v4.1.2`,
workflows not: `not the declared release v4.1.2: agentsmith-gates.yml:32
@v3.0.0; …`); green when all 17 agree. Eight mutations, each confirmed by
sha256 to change the file, run, and restored to its original hash; all fired:

| Mutation | Fired |
|----------|-------|
| M1 demands 17 pins | yes |
| M2 demands every pin differ from the release | yes |
| M3 demands the ranges be `^9` | yes |
| M4 demands an `x`-prefixed release | yes |
| S1 `eval-scorecard.yml` left on `v4.1.0` | yes |
| S2 a CD action pinned to `@main` | yes |
| S3 `providers.json` setup back to `v3.0.0` | yes |
| S4 the `evals` port's range left at `^3` | yes |

## Pass 2 — findings: 0

Scope: the whole diff again after Pass 1. Re-read: every `-`/`+` pair in
`.github/` is the same line with `@v3.0.0` → `@v4.1.2` (16 pairs, counted);
`providers.json` changes one setup and four ranges and still parses; the
rendered rule files differ only by the rename; the comments "AgentSmith 3.0.0:
no copy of AgentSmith is kept here" are history and stay true; `contract/gate/v3`
is the contract's version, not the framework's, and stays. The local/CI
version split (4.0.1 vs 4.1.2) is declared in the design, the archive row and
the handoff. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one release named in 17 places by necessity (GitHub resolves each `uses:` itself); the new test parses all of them against providers.json (`pin-unremovable-duplicates`).
Group 2 · Quality / safety            [x] checked — `use-existing-apis`: `agentsmith sync` rejected for a measured reason (it pins v4.0.1, also not a tag, and rewrites the workflows); the rule files rendered by the provider's own command. `environment-parity`: local 4.0.1 vs CI 4.1.2 declared, not hidden. CD steps' secrets inputs unchanged.
Group 3 · Architecture / hygiene      [x] checked — `two-owners-two-cadences`: every input and output used here checked at v4.1.2. `docs-match-behaviour`: providers.json's ranges say ^4; rule files name agentsmith/ paths; plan Q9 answered; levers' CI row and handoff. PB-135 opened and archived with evidence.
Group 4 · Process                     [x] checked — owner-approved (2026-12-20); design scope widened before the rule files were written; test shown red on a partial repin; staged by explicit path; one commit with both trailers; **not pushed** (the owner approved one push, not this one).
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — `gate-integrity`: the Python, gate, eval and security jobs could not run at all; the failure was read from GitHub, not assumed. `ambiguous-signals`: "failed at Set up job" is not a verdict, and no record claims a green API/gates/evals run until one is read. 8 mutations, all fired.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change; CD secrets untouched.

Tests added:           services/api/tests/test_ci_workflow_refs.py::test_every_agentsmith_pin_is_the_declared_release — every AgentSmith `uses:` names providers.json's release, every port's range is that major, at least 16 pins found.
Mutation-checked:      yes — 8 (4 test-side, 4 source-side), all fired.
Fixtures re-pinned:    KG fixture rebuilt; rule files re-rendered by the provider.
Gates run:             2026-12-20 on 6b697f2 + this change.
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              493 passed in 224.25s (492 before; +1)
                         Unit not re-run: no apps/web file changes; CI: Web passed on GitHub on 35bf1c7 (271 is the local count)
                         ruff 0.15.20  check: All checks passed!   format --check: 178 files already formatted
                         process-gate ci --base 2a84204 --head 35bf1c7: exit 0 (89 commits, 64 gated)
                         process-gate rules check: 11 current (5 drifted before)
                         bash .githooks/process-gate kg check: ✅ 451 files, 203 guardrails, 129 edges (451 / 201 / 129 before)
                         Not run: AgentSmith 4.1.2 itself. CI will be its first run against this repository.
```
