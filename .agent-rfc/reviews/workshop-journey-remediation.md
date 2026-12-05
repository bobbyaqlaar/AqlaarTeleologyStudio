# Review — workshop-journey-remediation

Design: `.agent-rfc/designs/workshop-journey-remediation.md`

**Files:** the design's sixteen scope globs, slice by slice —
`.github/workflows/ci-python-fastapi.yml` and a new frontend job (S4, S5);
`apps/web/components/shell/*` (S6, S12); `apps/web/app/engagements/[id]/review/page.tsx`
(S7, S12); `apps/web/components/alignment/*` and `apps/web/components/reality/*`
(S6, S8); `apps/web/components/initiatives/*` (S10);
`apps/web/components/process/*`, `apps/web/components/process-model/*`,
`apps/web/components/bpmn/*` and `services/api/process_model_router.py` (S9, S11);
`apps/web/components/workshop/*` (S13); `apps/web/e2e/**` and the six
`.agent-rfc/reviews/wizard-step*.md` records (S14);
`services/api/process_router.py` (S15); plus `apps/web/lib/**` and
`services/api/tests/**` throughout.

**No passes yet — this record was opened with the design (S1), before any code.**
S4 adds `## Pass 1 — findings: N`; each later slice adds the next pass in its own
commit and rewrites `## Sign-off` to cover the cumulative state, the way
`.agent-rfc/reviews/wizard-step6-initiatives.md` carries four.

**Standing obligation for every pass, because it is the defect F12 names.**
`~/.agent-framework/docs/validation-checklist.md` Step 2.4 requires that
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
`matches-the-existing-component-language` be **declared** unverifiable with what
was looked at by eye, never marked `[x] checked` by implication. An unchecked
lever and a satisfied one must not read the same way. Each pass also records which
`apps/web/node_modules/next/dist/docs/` guide was read for the code it touched
(next@16.2.9), per `apps/web/AGENTS.md`.

**Baseline the passes are measured against**, run on `e313128` before S4:

```
cd apps/web && npm test                    168 passed, 0 failed
API suite (Postgres + Fuseki up)           397 passed, 0 failed
bash .githooks/process-gate kg check       ✅ 412 files, 166 guardrails, 101 edges
npx tsc --noEmit                           45 errors / 21 files   (S5 ratchet, PB-113)
npm run lint                               543 errors, 8713 warnings (S5 ratchet, PB-113)
GitHub Actions                             has never run this main — ci-python-fastapi.yml
                                           calls a missing eval-ttft-live.yml (S4)
```

**Correction to the design, 2026-12-05 (before any code).** The design's 14
pillar answers were written with a bold id and the verdict in backticks, a form
`gate_models.py:911` cannot parse, so the gate read all 14 as unanswered and the
session-start hook refused the record ("'## Pillars' does not answer P1"). The
answers were rewritten to the form every other design in `.agent-rfc/designs/`
uses — `- P<n> applies|n/a|gap — <why>` — and the fix was verified by calling the
gate's own `check_design` on the file rather than by eye: 0 errors, and
`gate_models.pillar_kinds` returns a verdict for all 14. No pillar answer's
content changed. The same call over every file in `.agent-rfc/designs/` leaves
only the two known owner-only records failing (`agentsmith-2-0-upgrade.md` P1
`TODO`, `governance-enforcement-tenant.md` T-D1 unapproved). This is
`guards-must-be-able-to-fail` applied to the record itself: a design the gate
cannot read is not a design, and it took a hook message rather than a check of
mine to notice.

## Pass 1 — findings: 0

**Slice S4** — `.github/workflows/ci-python-fastapi.yml` and the new
`services/api/tests/test_ci_workflow_refs.py`. Reviewed against the levers the
slice names (`gate-integrity`, `guards-must-be-able-to-fail`,
`implemented-not-invoked`) plus the signal-integrity group, because what this
slice ships *is* a gate.

- `gate-integrity` — OK, and this is the defect. `ci-python-fastapi.yml:188-191`
  declared `eval-ttft-live: uses: ./.github/workflows/eval-ttft-live.yml`, and
  `ls .github/workflows/` returns eight files, none of them that one
  (`grep -rn "uses:[[:space:]]*\./" .github/workflows/` → five local calls, four
  resolving, line 190 not). GitHub rejects a workflow whose called reusable
  workflow is missing and rejects it *whole*, so ruff, `ruff format --check`,
  `kg check`, the RFC gate and the API suite in the `guardrails` job had never
  run. The job was removed rather than satisfied: the four eval workflows beside
  it are rendered by `agentsmith sync` from the framework's
  `workflow-templates/`, TTFT is opt-in there, and a hand-written
  `eval-ttft-live.yml` would be a fifth file no template owns. The removal
  leaves a comment naming what went, why, and that restore path.
- `guards-must-be-able-to-fail` — OK, shown both ways rather than argued.
  `test_every_called_workflow_exists` against the workflow as it stood fails and
  names the call: `1 failed`, message
  `.github/workflows/ci-python-fastapi.yml:190 calls ./.github/workflows/eval-ttft-live.yml`.
  Against the fixed workflow: `1 passed`. The plan's own yaml check now prints
  `['eval-fairness', 'eval-hallucination', 'eval-scorecard', 'guardrails', 'security-checks']`
  and exits 0.
- `check-that-fires-on-everything` — OK. The membership assertion alone passes
  vacuously on a walk that collects nothing, so the test asserts
  `WORKFLOW_DIR.is_dir()` and a non-empty `refs` first. That guard was run, not
  reasoned about: the same collector pointed at an empty temporary directory
  collects `[]`, the non-empty assertion raises
  ``no `uses: ./...` call collected under /var/folders/.../tmpo55qrsc_``, and the
  `missing == []` assertion over that same empty walk evaluates `True` — which
  is exactly the pass this test now cannot give.
- `test-the-contract` — OK. The test reads the workflow files on disk and asks
  the filesystem whether each `./`-local target resolves. It asserts on the
  artifact GitHub will load, not on the collector it just fed.
- `implemented-not-invoked` — OK. The new file is collected by the gate that
  runs it, not just written: the full API suite reads `398 passed` against the
  397 of this record's baseline, and `ci-python-fastapi.yml`'s "Run tests (API)"
  step runs `services/api/tests`, which is where it lives.
- `minimal-host-dependency` — OK. The scan is a line regex, not `yaml.safe_load`.
  PyYAML is absent from `services/api/requirements.txt` (`grep -in yaml` → no
  match); it would arrive only as a transitive extra of `uvicorn[standard]`, and
  a guard must not rest on a package its own gate environment does not declare.
  `test_governance_ci.py` text-scans the same files for the same reason.
- `no-copy-paste` / `parameterize-dont-clone` — OK, checked and deliberately not
  merged. `governance_bypasses()` in `test_governance_ci.py` also walks workflow
  text line by line, but it answers a different question (`continue-on-error`,
  `|| true`). Two guards sharing a shape is not two copies of a function;
  parameterising one walker over both would couple them, so a change to one
  could silently weaken the other.
- `aggregates-name-their-scope` — OK. The failure message names the calling file,
  its line and the target, so the count is never a bare number.
- `docs-match-behaviour` — **checked, with one sentence left stale on purpose.**
  `docs/review-levers.md:121` (written by S3 yesterday) says "`eval-ttft-live.yml`
  **does not exist**, and `ci-python-fastapi.yml:190` calls
  `./.github/workflows/eval-ttft-live.yml`". The first clause stays true — the
  file still does not exist, which is the point — and the row's conclusion
  ("never run on this `main`") also stays true, because this `main` is unpushed,
  so GitHub has still run nothing. [Corrected in Pass 2: this said "44 commits
  unpushed". `git rev-list --count origin/main..HEAD` reads **48** at that
  commit; 44 was the count at `cc6f513`, three commits earlier. The conclusion
  does not change.] Only the "`:190` calls"
  clause is now false. It is **not** fixed here: `docs/**` is outside this
  design's sixteen scope globs, and S4's declared files are the workflow and the
  test. S5 already appends a **Web CI** row to that same § Repo gates section
  and is the place to correct the clause in the same edit. Recorded rather than
  silently carried.
- `backlog-discipline` — no row to archive. `grep -rn -i "ttft"` over the backlog
  returns nothing; the blocker was found by the plan's own re-verification, not
  filed. Four rows (PB-050, PB-100, PB-104, T3) carry the sentence "GitHub has
  not run this `main`", and every one of them is still accurate today for the
  reason above: the cause is removed, the push has not happened.
- `grep-for-siblings` — done. `grep -rn "eval-ttft\|ttft"` excluding
  `node_modules` and `.git` finds no second dangling call anywhere in
  `.github/workflows/`. The remaining hits are prose (`handoff.md:84`, the design
  at `:186`, `docs/review-levers.md:121`, two AgentSmith-side design records) and
  the stale copy under `.claude/worktrees/beautiful-kapitsa-d578d8/`, which is a
  worktree, not this tree.
- `run-the-gates-ci-lists` — the gates `docs/review-levers.md` § Repo gates lists
  were run, not the remembered ones. See the sign-off block. Playwright was
  **not** run: `sso-required` fails closed without Keycloak on 8081
  (`apps/web/playwright.config.ts:11-13`) and `ots-keycloak-1` is stopped, so no
  browser walk is claimed for this slice. S4 renders nothing, so there is nothing
  a browser could have shown.

**The three levers this record obliges every pass to declare.** For S4 they are
**n/a — not deferred, not checked, not applicable**: this slice ships one yaml
comment block, one deleted job and one Python test. There is no screen, no
component, no route and no rendered control in it.

- `keyboard-and-screen-reader-operable` — **n/a.** No control, no icon, no focus
  order exists in these two files.
- `works-at-real-viewport-sizes` — **n/a.** Nothing renders at any viewport.
- `matches-the-existing-component-language` — **n/a.** No component. The nearest
  equivalent, matching the *test* language of its neighbours, is answered above
  under `minimal-host-dependency` (text-scanned like `test_governance_ci.py`).

**Next.js guide read:** none, and none was needed — `apps/web/AGENTS.md` requires
a `node_modules/next/dist/docs/` guide before writing apps/web code, and S4
writes none. Declared rather than left to inference.

## Pass 2 — findings: 0

**0 in the slice's files; 1 pre-existing blocker surfaced outside them.** The
heading carries the count alone: `process_gate.py:373` anchors
`^##\s+Pass\s+(\d+)\s+[—–-]+\s+findings:\s*(\d+)\s*$` and a heading with
anything after the number does not parse as a pass at all, which is the same
class of mistake as the pillar-form correction above. Checked with
`check_review`, not by eye.

**Slice S5** — `.github/workflows/ci-web.yml` (new), `apps/web/ci-baseline.json`
(new), `docs/review-levers.md` § Repo gates, and three tests added to
`services/api/tests/test_ci_workflow_refs.py`. The count scopes to those files,
the way this record's **Files** header scopes a pass to the design's globs. One
pre-existing blocker that S4 made *visible* is recorded below and filed as
**PB-116** rather than folded in; it is in files outside this design's scope, so
the gate would refuse it under this design.

- `gate-integrity` — OK. Before this slice no workflow in the repository
  mentioned `node`, `npm` or `setup-node` (`grep -rn "setup-node\|npm " .github/`
  → nothing but this new file), so `cd apps/web && npm test` ran only on a
  developer's machine while `docs/review-levers.md` listed it as a gate. The job
  now runs it on every push and pull request. The three gate steps are tagged
  `# agentsmith:gate`, and the tag was verified against the lister that consumes
  it rather than by eye: `gate_steps.gates(root)` returns **5** steps — the two
  in `agentsmith-gates.yml` and the three new ones, with
  `working_directory='apps/web'` resolved from the job's `defaults.run`. An
  untagged gate would be a gate no list can read.
- `guards-must-be-able-to-fail` — OK, and this is the lever the slice turns on.
  The two ratchet bodies were extracted **from the workflow itself** (yaml-parsed,
  not retyped) and run with `bash -eo pipefail` in `apps/web`:
  - against a baseline temporarily zeroed to `{"tsc_errors": 0, "eslint_errors": 0}` —
    `Type errors do not increase` **exit 1**, `Lint errors do not increase`
    **exit 1** (`❌ lint errors rose from 0 to 543`);
  - against the committed baseline — **exit 0** and **exit 0**, printing
    `tsc errors: 45   baseline: 45` and `eslint errors: 543   baseline: 543`.
  The edit was discarded and `git diff -- apps/web/ci-baseline.json` is empty;
  it is not in the commit.
- `ambiguous-signals` — OK, and run, not asserted. An unreadable baseline must
  not read as zero, so the body validates it before `tsc` or `eslint` is
  invoked. Four mutations of `ci-baseline.json`, each discarded afterwards:
  `tsc_errors` a string, `tsc_errors` missing, `tsc_errors` `-1`, and
  `eslint_errors` `5.5` — **all four exit 1** with
  `could not read the count: … is missing, negative or not an integer`. The
  count side has the same property: `tsc` exiting non-zero while no `error TS`
  line was found means the *parse* broke, and the step says so and exits 1
  instead of reporting a clean zero.
- `check-that-fires-on-everything` — OK. `test_no_gate_step_is_tagged_on_a_uses_step`
  would sweep nothing and report clean if the tag were ever renamed, so it counts
  the tags it found and fails on zero. Fired for real: with
  `# agentsmith:gate` replaced by `# plain comment` across a copied tree it
  raises `no '# agentsmith:gate' tag found`.
- `test-the-contract` — OK, with one correction to how it was first written.
  `test_web_ci_runs_the_unit_gate` asserts on `ci-web.yml` as GitHub will read
  it, and on the first run it **failed against my own workflow**: the two
  counting commands used `grep … || true`, which the step's own
  swallowed-failure sweep flagged at lines 72 and 113. The workflow was changed,
  not the test — `|| count=0` and `|| summary=""`, whose zero is then validated
  against the tool's exit status. A `|| :` would have silenced the test while
  keeping the smell, which is the opposite of what the lever asks.
- `guards-must-be-able-to-fail`, applied to the three new tests themselves —
  eight mutations run against copied trees, all eight fired: the `npm test` step
  replaced by `echo skip`; its tag removed; `continue-on-error: true` added
  (caught at the line it was added to); `eslint_errors` as `"543"`;
  `tsc_errors` as `true` (`bool` is an `int` in Python, so the test rejects it
  explicitly); the baseline file deleted; the tag moved onto the
  `actions/checkout@v4` step; and the tag removed everywhere.
- `environment-parity` — OK, with the one honest gap named in the workflow.
  Node is pinned to `22` in the workflow because `apps/web` declares the version
  nowhere — no `.nvmrc`, no `engines` in `package.json` (both checked). The
  machine the gate is measured on is `v22.17.1`. The comment says to read the
  version from `apps/web` if it ever declares one, rather than keeping two
  answers. `npm ci` is used, and `apps/web/package-lock.json` is tracked
  (`git ls-files`).
- `failure-mode-visibility` — OK. Both ratchet steps print the measured count
  and the baseline on every run, pass or fail, and the falling case says which
  number to lower and where. A run that improves the counts is not silent.
- `run-the-gates-ci-lists` — OK. `docs/review-levers.md` § Repo gates now has a
  **Web CI** row naming the workflow, the three steps and the ratchet file; the
  **Typecheck/Lint** row says what is now a gate (a rise) and what is not (a
  red absolute count); and the **CI** row's two false clauses are corrected —
  see below.
- `docs-match-behaviour` — OK, and Pass 1's carry is **closed**. Pass 1 left
  `docs/review-levers.md:121` saying "`ci-python-fastapi.yml:190` calls
  `./.github/workflows/eval-ttft-live.yml`", true until S4 and false after it,
  and named S5 as the place to fix it. Done here: the row now says the file
  still does not exist, that nothing calls it as of `88868ae`, that the workflow
  therefore loads, and which test holds that true. The file count went from
  **eight** to **nine** with `ci-web.yml`.
- **Correction carried into Pass 1.** Pass 1 and its sign-off said this `main`
  was "44 commits unpushed". `git rev-list --count origin/main..HEAD` reads
  **48** at `88868ae`; 44 was the count at `cc6f513`, three commits earlier, and
  it was taken from a brief rather than measured. Pass 1 is annotated in place.
  The conclusion it supported — GitHub has run nothing, so no row may be called
  green — is unchanged, and this slice makes 49.
- `backlog-discipline` — **PB-113** was already filed by S3 and needed no new
  row; the ratchet file's `_about` and the two new doc rows point at it, and its
  numbers (45 / 543, 1 error and 207 warnings `--fix`-able) were re-measured on
  `88868ae` and are unchanged. **PB-116 is new**, see below.

**The blocker this slice surfaced and did not fix — PB-116.**
S4 made `ci-python-fastapi.yml` loadable, so for the first time it is worth
asking what that workflow will actually do. Its steps were run locally with the
pinned `ruff==0.15.20`: `ruff check .` → **All checks passed**, but
`ruff format --check .` → **3 files would be reformatted** —
`services/api/alignment_router.py`, `services/api/engagements_router.py`,
`services/api/stream_scope.py`, with 160 already formatted. That step
(`ci-python-fastapi.yml:88`) is blocking, so the first push of this `main` fails
there. None of the three files is in this slice; none has been touched by any
slice; and none is inside this design's sixteen scope globs (the design names
`services/api/process_router.py`, `services/api/process_model_router.py` and
`services/api/tests/**` only), so committing a reformat under this design would
be refused path by path. Filed as **PB-116**, which needs a one-file design
record and a commit that does nothing but format those three. **"CI can run now"
is not "CI is green."**

**The three levers this record obliges every pass to declare.** Still
**n/a** for S5, and for the same reason as S4, which is worth stating rather
than implying: this slice ships a workflow, a JSON counter file, a doc table and
three Python tests. It renders nothing.

- `keyboard-and-screen-reader-operable` — **n/a.** No control exists in these
  files.
- `works-at-real-viewport-sizes` — **n/a.** Nothing renders at any viewport.
  Note that S5 makes this lever *enforceable* later: every UI slice's assertions
  go into `npm test`, which this job now runs — but that is S6 onward, not a
  check performed here.
- `matches-the-existing-component-language` — **n/a.** No component. The
  workflow does match the existing *workflow* language: `concurrency` keyed on
  `github.ref` with `cancel-in-progress`, `timeout-minutes: 20`,
  `actions/checkout@v4` and the `# agentsmith:gate` tag placement all copied
  from `ci-python-fastapi.yml` and `agentsmith-gates.yml`.

**Next.js guide read:** none, and none was needed — `apps/web/AGENTS.md` asks for
a `node_modules/next/dist/docs/` guide before writing apps/web **code**. S5 adds
one JSON file under `apps/web` and no TypeScript, TSX or config that Next reads.
Declared rather than left to inference.

## Sign-off

Covers **S4 and S5**, cumulatively. S6–S15 have not landed under this design;
this block is rewritten as each lands.

```
Group 1 · DRY & shared code           [x] checked — ci-web.yml copies ci-python-fastapi.yml's shape (concurrency, timeout, checkout, gate-tag placement) rather than inventing a second one; the workflow scanner stays separate from test_governance_ci.py's by intent
Group 2 · Quality / safety            [x] checked — both ratchet steps shown to exit 1 on a rise and on an unreadable count, 0 on the committed baseline; no `|| true`, no continue-on-error anywhere in either workflow
Group 3 · Architecture / hygiene      [x] checked — Pass 1's carried doc clause is closed; one NEW out-of-scope blocker (ruff format, 3 API files) is filed as PB-116, not hidden and not folded in
Group 4 · Process                     [x] checked — two slices, two commits, both trailers each, design record pre-existing; the baseline mutation was discarded and is not committed
Group 5 · Intuitive UI                [x] n/a — neither slice renders anything
Group 6 · Signal integrity            [x] checked — four unreadable-baseline mutations and eight test mutations fired; the gate-tag sweep counts what it swept
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path touched

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable        n/a — nothing to operate
  works-at-real-viewport-sizes               n/a — nothing renders
  matches-the-existing-component-language    n/a — no component
  Declared, not ticked, per this record's standing obligation. S5 makes them
  ENFORCEABLE for S6 onward (npm test now runs in CI); it does not check them.

Tests added:           services/api/tests/test_ci_workflow_refs.py — 4 total
                       S4: test_every_called_workflow_exists
                       S5: test_web_ci_runs_the_unit_gate, test_web_ci_baseline_is_readable,
                           test_no_gate_step_is_tagged_on_a_uses_step
Mutation-checked:      yes, twelve mutations, every one fired. S4: 1 (empty-walk vacuity) plus the
                       real before/after. S5: 8 against the three new tests, and 4 against the
                       ratchet's baseline reader. Plus the ratchet itself: exit 1 / exit 1 against
                       a zeroed baseline, exit 0 / exit 0 against the committed one, bodies
                       extracted from ci-web.yml rather than retyped.
Fixtures re-pinned:    apps/web/ci-baseline.json is NEW and is the pinned baseline: tsc_errors 45,
                       eslint_errors 543, both re-measured on 88868ae (npx tsc --noEmit | grep -c
                       "error TS" → 45; npm run lint → 9256 problems, 543 errors, 8713 warnings).
                       .agent-rfc/fixtures/knowledge_graph.json rebuilt for the new test file.
Gates run:             cd apps/web && npm test                        168 pass, 0 fail
                       API suite (Postgres 5434 + Fuseki 3030 up)     401 passed (397 + 4 new)
                       ruff==0.15.20 check .                          All checks passed
                       ruff format --check . (new/changed files)       clean
                       gate_steps.gates()                             5 tagged steps, 3 of them new
                       bash .githooks/process-gate kg check           green
Not run:               Playwright — ots-keycloak-1 is stopped, sso-required fails closed without
                       Keycloak on 8081, and ci-web.yml deliberately does not run it.
                       No browser walk is claimed for either slice; neither renders.
Known red, declared:   ruff format --check . over the WHOLE repo → 3 files (PB-116). Outside this
                       design's scope globs; it fails ci-python-fastapi.yml on the first push.
                       tsc 45 / eslint 543 absolute counts (PB-113). Ratcheted, not zeroed.
GitHub Actions:        still has run nothing. 49 commits ahead of origin/main and unpushed. S4
                       removed the reason the API workflow could not load and S5 adds the frontend
                       job, but neither has executed on GitHub, and PB-116 says the API workflow
                       will go red at the format step when it does.
```
