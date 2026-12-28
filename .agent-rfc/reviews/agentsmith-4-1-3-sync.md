# Review — agentsmith-4-1-3-sync

Design: `.agent-rfc/designs/agentsmith-4-1-3-sync.md`

**Commits on this branch (base `origin/main` `8e17820`, the owner's choice):**

1. `chore(framework): sync AgentSmith 4.1.3` — exactly what `agentsmith sync
   --yes` wrote and printed as its commit (`Design: .agent-rfc/designs/adoption.md`,
   `Review: n/a: framework sync 4.1.3`, accepted by the gate because every
   gated file matches `scaffold.json`): `.githooks/commit-msg`,
   `.githooks/process-gate`, seven rule files, `adoption.md`'s scope,
   `scaffold.json` (framework_version 3.0.0 → 4.1.3, the seven rule files now
   recorded), and the graph.
2. This record's commit: `providers.json` `gate.setup`; the eight workflows
   through `render_provider`; `test_ci_workflow_refs.py`; the graph.

## Measurements

| What | Reading |
|------|---------|
| `agentsmith version` | 4.1.3 |
| AgentSmith `v4.1.3` | tag object `7a20ae8` → commit `4d93a70`, local checkout and `gh api …/AgentSmithPvt/git/refs/tags/v4.1.3` |
| `gh api repos/bobbyaqlaar/AgentSmithPvt` visibility | **public** (2026-12-29) — the checkout works with `github.token` today |
| `sync.plan_sync` before | stale: 2 hooks, 7 rule files; gates workflow and `providers.json` not in the manifest → left |
| `process-gate kg check` before | stale (4.1.3 graph format) → regenerated |
| `process-gate rules check` before / after | 7 of 11 drifted / **11 current** |
| Rule-file changes, read whole | additions only: an `## Invariants` rule; Testing Guardrails adds "test the property … oracle that shares no code … mutation-checked one entry at a time … every claim names its test"; Gate Integrity adds "one rule, judged before and after"; Fixture Drift adds "a derived file is rebuilt from nothing"; Ambiguous Signals adds "answer definitely only from a closed list". Nothing removed or reworded. `commit-msg` adds the `agent-trailers` call (never fails a commit) |
| Actions at v4.1.2 vs v4.1.3 | `gcp-auth`, `build-push-ghcr`, `deploy-placeholder`, `rollback-notify` unchanged; `setup-agentsmith` 9+/7− (comments, the checkout-path note); all five exist at `v4.1.3` |
| Provider uses after | 16 (`setup-agentsmith` ×8, four CD actions ×2), one checkout in each of 8 jobs, each after the job's own `actions/checkout` |
| `kg check` after | ✅ 474 tracked files, 247 guardrails (this design and review included), 1373 edges, byte for byte with a build from nothing — the graph indexes tracked review records, so it was regenerated once more after this record was first committed and amended in |
| ruff 0.15.20 | check: All checks passed; format --check: 191 files already formatted |

## Pass 1 — findings: 2

Scope: the whole diff against every group of `docs/review-levers.md`.

1. **Group 1 (dead code).** `workflow_jobs` returned each job's first-line
   index and nothing read it. Dropped.
2. **Group 6 / `ambiguous-signals`.** The test matched a checkout's
   `repository:` case-sensitively while GitHub names ignore case (and the
   test's own `REMOTE_AGENTSMITH` already ignores case): a checkout written
   `bobbyaqlaar/agentsmithpvt` would have read as "0 provider checkouts", a
   false red. Now compared case-insensitively; a mutation that lower-cases it
   is shown to pass.

Also checked and not findings:

- **The exemption in `test_every_called_workflow_exists`** is exactly the
  `./.agentsmith-provider/` prefix; both halves must collect something; every
  exempted use is held by the pin test to a checkout earlier in its job. What
  neither test proves is that an action *name* exists in the provider at the
  release — the remote form had no such test either (GitHub said so at "Set up
  job"). Measured here instead: all five exist at `v4.1.3`.
- **A failed provider checkout in CD** (e.g. the repository goes private and
  the secret is not set): the checkout is before `gcp-auth`, the build and the
  deploy, so nothing is deployed; the `failure()` notify step, which also runs
  from the provider, then fails too. Before, the job failed at "Set up job"
  with no notify either. Not worse.
- `runs-on: ${{ vars.AGENTSMITH_RUNNER || 'ubuntu-latest' }}` (gates workflow
  only): unset → as before.

**Tests and mutations.** `test_every_agentsmith_pin_is_the_declared_release`:
red before (old `gate.setup`; then, with `providers.json` moved, every old
remote `uses:` listed), green after. Ten mutations, each confirmed by sha256 to
change the file and to be restored:

| Mutation | Result |
|----------|--------|
| a checkout `ref:` left at `v4.1.2` | fired |
| a remote `uses: bobbyaqlaar/AgentSmithPvt/…@v4.1.3` put back | fired |
| the old public name, lower case, remotely | fired |
| a job whose checkout names another repository | fired (0 checkouts) |
| the read token dropped | fired |
| checked out into another path | fired |
| the provider used before its checkout | fired |
| `gate.setup` on the old repository | fired |
| `gate.setup` at `v4.1.2` | fired (8 jobs listed) |
| the checkout's repository in lower case | passes, as it must |

## Pass 2 — findings: 0

Scope: the whole diff again after Pass 1. `providers.json`: one value. The
workflows: 8 identical provider-checkout insertions, 16 `uses:` rewrites, one
`runs-on` line, counted with `sort | uniq -c`; every other byte of the
tenant's own workflow edits (S4, S5, PB-120, PB-153, PB-154) unchanged. The
test file: re-read whole; ruff clean. Nothing found.

## Pass 3 — findings: 1

Scope: two findings from the sibling tenant syncs, checked against this branch.

1. **Group 2 / P12.** The provider checkout lands in the workspace, so a
   root-context `docker build` would copy AgentSmith's private source into an
   image. Not reachable today (no root `Dockerfile`: CD's `build-push-ghcr`
   skips; compose builds from `./services/api`), but nothing stopped it.
   `.agentsmith-provider/` added to the root `.dockerignore`.

Also checked, not findings here: no `uses:` line names
`bobbyaqlaar/AgentSmith(Pvt)` remotely (`rg -i`; the pin test asserts it), and
`sync` did not flip `scaffold.json`'s `"agentic"` — it was already `false` on
`origin/main`, and `f883fd6` changed `adoption.md` by scope lines only. (Whether
`false` and that file's "not an agentic application" are right for this repo
is older than this change, and not its question.)

## Pass 4 — findings: 0

Scope: the whole diff again after Pass 3: `.dockerignore` gains one comment
line and one pattern; nothing else moved. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the provider's `sync` and `render_provider` wrote every generated byte; no second copy of their logic here.
Group 2 · Quality / safety            [x] checked — the token is read by secret name, `persist-credentials: false`; no value written; the provider checkout is in `.dockerignore`.
Group 3 · Architecture / hygiene      [x] checked — no package; no backlog/burn-down row, to stay clear of the 6 local commits.
Group 4 · Process                     [x] checked — owner chose the base; design before the gated edits; sync committed as the provider wrote it; not pushed.
Group 5 · Intuitive UI                [x] n/a — no screen changes.
Group 6 · Signal integrity            [x] checked — no CI run on 4.1.3 claimed; the full API suite ran on local main + this diff, not this exact tree, and says so.
Group 7 · Auth & session integrity    [x] n/a — no auth code changes.

Tests added:           test_ci_workflow_refs.py — the pin guard rewritten for the checkout form; the called-workflow guard's provider exemption.
Mutation-checked:      yes — 10 (9 fire, 1 must-pass passes); sha256 restored.
Fixtures re-pinned:    KG fixture regenerated by the provider (both commits).
Gates run:             2026-12-29.
                         kg check ✅   rules check: 11 current
                         web     npm test: 289 passed
                         API, this tree, DB-free modules: 213 passed (17 modules)
                         API, full, on local main 47a641b + this diff (before Pass 1; Pass 1 changed only test_ci_workflow_refs.py, 17 passed on this tree after): 691 passed, 2 skipped — the count PB-160 recorded; "LIVE OLLAMA TEST: NOT RUN"
                         ruff 0.15.20  check: All checks passed!   format --check: 191 files already formatted
                         process-gate ci origin/main..HEAD: exit 0 — 2 commits, both gated; sync commit accepted as `n/a: framework sync`; this one with a resolving Design and same-commit Review
                         Not checked by CI (GitHub jobs blocked by billing; not pushed).
```
