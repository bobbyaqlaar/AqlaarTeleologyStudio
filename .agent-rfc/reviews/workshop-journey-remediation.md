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

## Pass 3 — findings: 0

**Slice S6 (F1)** — `apps/web/components/shell/app-header.tsx`,
`apps/web/components/alignment/alignment-workspace.tsx`, the deletion of
`apps/web/components/teleology/objectives-context-panel.tsx`, and four tests in
`apps/web/lib/nav-truth.test.ts`. **The first slice under this design with a
screen in it**, so the three levers this record obliges every pass to declare
are, for the first time, *checked* rather than n/a — in a browser, against a
running app, and the evidence is below rather than a claim that they were
considered.

- `intuitive-journey` — OK. Every `file:line` in the plan's evidence block was
  re-verified at `78df674`, not taken from the plan: `WORKFLOW_STEPS`
  (`lib/constants/navigation.ts:32`) holds seven entries, none of them
  `workshop` or `reality`; `workflowStepHref` (`:139`) has a case per step and
  the `connectors` early return, and no case for either; the route grep returns
  the same five hits the plan lists. Reality is now reachable from Step 5 and
  the presenter from the header, both by clicking.
- **A route the plan did not mention.** `components/reality/reality-workspace.tsx:235`
  *already* linked to `/engagements/${engagementId}/workshop` ("Present this
  stream"). So the presenter was never orphaned from Reality — Reality was
  orphaned from everything, and the presenter with it. After S6 the presenter
  has two doors: the header, everywhere an engagement is in scope, and Reality.
  That is not a duplicate to remove; the header entry is the one that works from
  the step a consultant is standing on. It does mean the "unreachable" in F1 was
  one link short of the full story, and the Step-5 link alone would have fixed
  the chain.
- `implemented-not-invoked` / `no-redundant-artifacts` — OK, and the orphan is
  **deleted**, not re-wired. The grep was re-run immediately before
  `git rm`: three hits, all inside `objectives-context-panel.tsx` itself
  (`:9`, `:21`, `:30`). The plan is right that the review's proposed fix would
  revert two approved designs — `wizard-step2-current-flow.md:72` ("Removes
  premature `ObjectivesContextPanel` from Step 2") and
  `wizard-step3-data-model-graph.md:42` ("Remove `ObjectivesContextPanel` from
  Step 3") — both read at their cited lines, not quoted from the plan.
- `matches-the-existing-component-language` — **checked, in the browser, not
  by reading class names.** The Present entry is `buttonVariants({ variant:
  "ghost", size: "sm" })` + `gap-1.5`, which is what the header's other controls
  are; the Step-5 entry is `variant: "outline", size: "sm"`, which is exactly
  what `reality-workspace.tsx:235-243` already uses for its own "Present this
  stream" link. Computed at runtime, both render `h-7` (28px) with the design
  system's `focus-visible:ring-3 focus-visible:ring-ring/50` — identical to
  Settings, Refresh and "Bridge gaps with AI" beside them. No new primitive, no
  one-off.
- `keyboard-and-screen-reader-operable` — **checked, by operating it.** Both are
  real `<a href>` with `tabIndex 0`. Tabbing from the top of the document
  reaches Present as a header stop between "Enterprise functions directory (10)"
  and "Engagement settings and governance"; `getComputedStyle` on the focused
  element reports a 3px ring and it is visible in the screenshot taken at that
  moment. **Enter on the focused link navigated to
  `/engagements/eng-f27e122e/workshop`** — the keyboard path was walked, not
  assumed. The Step-5 link is tab stop 25 of 27, after "Bridge gaps with AI" and
  before the footer. Accessible names: `aria-label="Present this engagement"`
  (the visible text is just "Present", which is thin on its own) and the
  Step-5 link's own text, which already says what it compares.
- `works-at-real-viewport-sizes` — **checked, at two.** At **1280×800** — the
  projector width F16 names as where the Ask rail vanishes — both controls are
  in view, and `document.elementFromPoint` at each control's centre returns that
  control, so neither is overlapped: Present at x=954..1044 y=25, Compare at
  x=989..1256 y=195. At **375×812** both still render, `documentElement
  .scrollWidth` is exactly 375 (no horizontal overflow), and the Compare link
  wraps onto its own full-width row under the paragraph — the row is
  `flex-col sm:flex-row`, written that way for this reason.
- **One honest qualification on those two levers.** Both controls are 28px
  tall, which is under the 44px touch-target guidance. That is the design
  system's `size-sm`, shared with Settings, Refresh, "Bridge gaps with AI" and
  the stream chips on the same screen — so it is **the existing component
  language, and changing it here would be the one-off the lever forbids**. It is
  recorded as an observation about the system, not as a finding against S6, and
  it is not filed: a touch-target pass over the whole design system is a
  different piece of work from F1.
- `gate-integrity` / `guards-must-be-able-to-fail` — OK. Four tests added, all
  three of the plan's plus one it omits, and **every one of them mutation-checked
  against a deliberate break, seven in all, each restored afterwards**: the
  header's `data-slot` removed → test 4 fires; its `aria-label` removed → fires;
  its href pointed at `/settings` → fires; the Step-5 href pointed at
  `/initiatives` → fires; its label shortened → fires; the whole `initiatives`
  entry cut out of `WORKFLOW_STEPS` → test 3 fires with `expected: 7, actual: 6`;
  the deleted panel restored from `git show` → test 6 fires. Before the
  implementation, three of the four were red; `git diff` is clean of every
  mutation.
- **A fourth test the plan does not ask for.** The plan's Tests block pins the
  header link and the deletion but not the Step-5 link, which is the other half
  of F1 and the half the e2e journey in S14 depends on. `test("the gap-analysis
  screen offers a route to the baseline comparison")` pins the href and the
  label. An unasserted link is the next regression.
- `test-that-cannot-fail` — OK, and one real instance was caught and fixed
  mid-slice. The deletion sweep first read `lib/`, which includes the test file
  naming the strings it searches for, so it failed against itself. The fix is
  **not** an exemption for that file — a guard exempting itself is the lever's
  own example — but needles **built** at runtime
  (`["objectives","context","panel"].join("-")`, `` `Objectives${"Context"}Panel` ``),
  so the file contains neither literal and the sweep still reads every source
  file including its own. The sweep also asserts it walked more than 100 files
  before reporting clean.
- `test-the-contract` — partly, and the limit is stated rather than implied.
  `npm test` is `tsx --test` over `lib/` with **no DOM renderer**, so no test
  here mounts `AppHeader` and reads a rendered anchor; tests 4 and 5 assert on
  the component source text. What a rendered check would have added — focus
  order, the ring, the accessible name, the two viewports, Enter navigating —
  was done **by hand in a browser** and is recorded above. The two are not
  interchangeable and this pass does not pretend they are.
- `search-before-writing` / `no-copy-paste` — **a deliberate departure from the
  plan's file names, recorded here because the plan is specific.** It asks for
  the tests in `lib/constants/navigation.test.ts` (new) and
  `lib/shell/present-link.test.ts` (new). `lib/nav-truth.test.ts` already exists,
  already owns "the navigation tells the truth", and already has the `src()`
  helper both new files would need; `lib/shell/` does not exist at all. Two new
  files would have been a third and fourth copy of the same boilerplate, so all
  four tests went into `nav-truth.test.ts` **under the exact test names the plan
  specifies**, so its done-when stays checkable by name.
- `run-the-gates-ci-lists` — the three gate steps of `ci-web.yml` were run as
  CI will run them, extracted from the workflow: `npm test` **172 pass, 0 fail**
  (168 + 4); `tsc errors: 45 baseline: 45`; `eslint errors: 543 baseline: 543`.
  **Neither ratchet rose**, so the new code adds no type or lint error. The API
  suite is **401 passed**, unchanged — no Python file is touched by this slice.
- **The browser walk, stated plainly.** Run against `next dev` on
  **localhost:3001** and the API on **8000**, both started for this pass, on
  engagement `eng-f27e122e` ("Zeta"), which has six streams with `o2c` loaded.
  Not Playwright: `sso-required` still fails closed without Keycloak on 8081 and
  `ots-keycloak-1` is still stopped, so **no e2e run is claimed**. Two things
  seen and chased down rather than reported as defects: the presenter's first
  load showed "Couldn't load this workspace" with a CORS error on
  `/api/v1/teleology/...`, which was the client racing uvicorn's boot and did not
  recur once both were warm; and from a cold click the presenter sits on
  "Preparing workshop session…" for **about ten seconds** on this dev build
  before rendering "Prepare the session", because it loads process, ontology,
  comments and reality for every loaded stream plus the alignment report. That
  is a dev-build timing observation, not a defect, and not something this slice
  changes.
- `docs-match-behaviour` — the two open questions this slice touches are
  answered by evidence, not settled: **Q1** (is Reality a step, a tab, or an
  action on step 5?) and **Q2** (is the presenter a step or a mode?). S6 follows
  the plan: Reality is linked from Step 5 because
  `wizard-step5-gap-analysis.md:3-14` already lists
  `apps/web/components/reality/**` in step 5's own scope, and the presenter is a
  header action because `workshop-workspace.tsx:647-656` is a full-screen deck
  with its own header and an `Exit` back to the engagement home — read at those
  lines. If the owner answers differently, S6 is reworked and `WORKFLOW_STEPS`
  gains an entry; neither question blocks it.
- **Noticed, out of scope, not filed.** On the Gap Analysis screen the
  breadcrumb trail reads `Engagements › Zeta › Scope & Directory › Target State`
  while the heading and the stepper both say **Gap Analysis** (step 5). That is
  a nav-truth defect of the breadcrumb, not of S6's two links, and no slice of
  this plan owns it. Recorded here so the next pass over
  `components/shell/**` has it; left unfiled rather than minting a backlog id
  for something seen in passing.

**Next.js guide read:** `apps/web/node_modules/next/dist/docs/01-app/01-getting-started/04-linking-and-navigating.md`
(next@16.2.9), per `apps/web/AGENTS.md`, because this slice adds two `next/link`
navigations. It confirms `<Link href>` as the current API and that links are
prefetched when they enter the viewport; nothing in it deprecates what the
existing code and these two additions do.

## Pass 4 — findings: 0

**0 in the slice's files; 1 pre-existing blocker found in the browser and filed
as PB-117.** Slice S7 (F10) — `apps/web/app/engagements/[id]/review/page.tsx`,
`apps/web/app/engagements/[id]/streams/[streamId]/page.tsx`, and a new
`apps/web/lib/shell/engagement-route-props.test.ts`.

- `single-source-of-truth` — OK. The review route rendered `<AppShell>` without
  `enterpriseFunctions` or `functionUnits`, so `AppHeader` passed `undefined`
  twice to `FunctionDirectoryPopover`, and
  `resolveEnterpriseFunctions(undefined, undefined)` fell through
  `functionUnitsFor(undefined)` to the **full standard `FUNCTION_UNITS`
  library** (`lib/constants/function-units.ts:121-131`, read at those lines).
  The fix passes the engagement's own two fields, copied verbatim from
  `alignment/page.tsx`, which was read first rather than invented.
- **Measured in a browser, both ways.** `FUNCTION_UNITS.length` is **11**;
  engagement `eng-a774560a` has `enterpriseFunctions: 10`. On `/review`:
  before the fix the header's accessible name is **"Enterprise functions
  directory (11)"**, after it is **"(10)"**. That is the defect and its repair,
  read off the running app rather than argued from the call graph. The same
  count is printed twice more into the trigger badge and the popover label
  (`function-directory-popover.tsx:39, :48, :55`), so the wrong number was on
  screen three times.
- `grep-for-siblings` — **the test found a second offender the plan does not
  name.** The plan fixes `review/page.tsx` alone. Walking every `page.tsx` under
  `app/engagements/[id]`, fifteen files, thirteen render `<AppShell>` and **two**
  passed neither prop: `review/page.tsx` and
  `streams/[streamId]/page.tsx`. Both are the same defect with the same
  two-line fix, both are inside this design's `apps/web/app/engagements/**`
  glob, and both are fixed here. This is exactly the lever F10 says would have
  caught the original site: applying a fix route by route is how one gets
  missed.
- `aggregates-name-their-scope` / `ambiguous-signals` — OK. A count that silently
  falls back to someone else's catalogue is the sharp form of this: the screen
  did not say "unknown" or "0", it said **11**, confidently, on a sign-off
  screen where a consultant reads the number as the client's own directory. The
  fallback itself is **not** changed — it is correct for a legacy engagement
  with no config, and the plan is right that the defect was a caller passing
  nothing.
- `guards-must-be-able-to-fail` — OK, four mutations, each restored:
  `enterpriseFunctions` removed from the review route → the test fires naming
  `app/engagements/[id]/review/page.tsx`; `functionUnits` removed → fires on the
  same file; both removed from the stream-detail route → fires naming it; and
  the walk pointed at an empty directory → fires with
  `walked 0 page.tsx under app/engagements/[id]`. Before the fix the test was
  red and named **both** offenders.
- `test-that-cannot-fail` — OK, and designed against it. The test asserts the
  walk found ≥7 `page.tsx` **and** that ≥7 of them render `<AppShell>` before it
  asserts anything per-file, so a moved folder or a renamed file cannot read as
  a clean sweep. The exemption list is `NO_ENGAGEMENT_IN_SCOPE`, **empty**, and
  documented as exact paths only — a pattern would quietly exempt the next route
  added under the same folder. The two routes with no `<AppShell>` at all
  (`workshop/page.tsx`, the full-screen presenter, and
  `streams/[streamId]/process-model/page.tsx`) are filtered by the `<AppShell`
  test itself, not by an allowlist, so neither needs an entry.
- `search-before-writing` — the test is in `lib/shell/engagement-route-props.test.ts`,
  **the path the plan names**, and `lib/shell/` is created for it. Unlike S6's
  tests there is no existing home: this file's subject is route props, not
  navigation truth, and nothing in `lib/` walks `app/`. `npm test` globs
  `lib/**/*.test.ts`, which `sh` expands one level deep, so a file at
  `lib/shell/` is picked up — confirmed by the suite count rising 172 → 173.
- `run-the-gates-ci-lists` — `ci-web.yml`'s three steps, extracted from the
  workflow and run as CI will: `npm test` **173 pass, 0 fail**;
  `tsc errors: 45 baseline: 45`; `eslint errors: 543 baseline: 543`. Neither
  ratchet moved. The API suite is **401 passed** — no Python changed. The plan's
  own grep row now reads `review:1`, with `alignment:2 initiatives:2 reality:1
  settings:1 audit:1 connectors:1` unchanged, which is its stated expectation.

**PB-117 — the sign-off screen crashes, and blames the API for it.**
Loading `/review` for `eng-f27e122e` — the engagement S6 was walked on, whose
streams include `custom-claims-intake` — replaces the whole screen with
"Could not load engagement. The API did not return this view." The console says
`TypeError: Cannot read properties of undefined (reading 'shortLabel')` inside
`<ReviewWorkspace>`, and **every API request on that page returned 200**.
`review-workspace.tsx:311` does `VALUE_STREAM_META[stream.type].shortLabel`;
`VALUE_STREAM_META` has five keys and a custom stream type is not one of them.
`lib/constants/value-streams.ts:50` already has the safe helper
`streamShortLabel`, which falls back to the id; the review screen does not use
it. Two separate defects: the crash, and an error boundary that reports a client
render failure as a backend outage.

Checked, not assumed, before calling it pre-existing: the crash reproduces with
S7's change **stashed**, and does not reproduce on `eng-a774560a`, which has no
custom stream. `grep -rn "VALUE_STREAM_META\["` over `app`, `components` and
`lib` returns **34 sites in 16 files** against 8 uses of the safe helper — a
family, of which only the review screen was exercised. Not fixed here:
`components/review/**` is outside this design's sixteen scope globs, and a sweep
of 34 sites is a slice of its own, not a line in a slice about route props.
Filed as **PB-117**.

**The three declared levers.** S7 changes two `<AppShell>` prop lists and adds a
test; it introduces no control and no layout.

- `keyboard-and-screen-reader-operable` — **checked, and it is the point of the
  fix.** The number this slice corrects is read out as part of the control's
  accessible name: the trigger's `aria-label` is
  `Enterprise functions directory (${functions.length})`
  (`function-directory-popover.tsx:39`). A screen-reader user heard "11" on a
  screen whose client has 10 functions, which is worse than seeing it. Verified
  by reading the accessible name out of the accessibility tree before and after.
- `works-at-real-viewport-sizes` — **n/a.** No layout changes; the popover and
  its trigger are untouched and were checked at two viewports in Pass 3.
- `matches-the-existing-component-language` — **checked, trivially.** The two
  added lines are the exact prop names and source expressions
  `alignment/page.tsx` and `initiatives/page.tsx` already use. No new prop, no
  new component, no new shape.

**Next.js guide read:** none newly required — S7 adds no navigation, no new
route, no data fetching and no client component; it passes two existing props
through an existing server component. The linking guide read for Pass 3
(`01-app/01-getting-started/04-linking-and-navigating.md`, next@16.2.9) remains
the one this work touched. Declared rather than left to inference.

## Pass 5 — findings: 0

**0 in the slice's files; one step of the plan refused on scope, and one
pre-existing a11y defect observed in the browser and left unfiled.**
Slice S8 (F7) — `apps/web/components/reality/reality-workspace.tsx`,
`apps/web/components/alignment/alignment-workspace.tsx`,
`apps/web/components/alignment/alignment-heatmap.tsx`,
`apps/web/components/alignment/alignment-detail-panel.tsx`,
`apps/web/e2e/reality-scoped-edit.spec.ts`, and a new
`apps/web/lib/alignment/score-vocabulary.test.ts`.

- `one-verdict` / `ambiguous-signals` — OK, and the point of the slice. Read at
  `services/api/alignment_router.py:122-155`: every term `_score_unit` totals is
  a capture-coverage ratio — `goals_defined` (goals present 10 + ambitions
  present 10), `process_evidence` (`_ratio_points(step_count, 3, 20)`),
  `system_coverage`, `ontology_coverage`, `goal_traceability`, `feedback_clear`.
  None asks whether what was captured serves the stated purpose. The screens
  nonetheless rendered the total under the word "alignment" and toned it like a
  judgement (`score-badge.tsx:5-28`, ≥70 success / ≥40 warning / else error), so
  one number carried two meanings: "nothing documented" and "not aligned". The
  word is now reserved for the human verdict, which is **PB-109** (Open,
  `docs/PRODUCT_BACKLOG.md:88`, blocked on PB-108) — named rather than implied.
- `aggregates-name-their-scope` — OK. `alignment-detail-panel.tsx` now states
  above the six bars that all six measure how much is captured, not whether it
  serves the purpose. The six row labels are **unchanged**: `BREAKDOWN_ROWS`
  (`:26-36`) already names them "Outcomes defined / Process steps mapped /
  Systems on steps / Data model coverage / Concept → outcome links / Feedback
  resolved", which the plan is right to leave alone.
- `grep-for-siblings` — the plan's own sibling (`alignment-heatmap.tsx:88`, the
  `Gap score` column header) is renamed. Walking the data rather than the
  directory, `grep -rn "Alignment score\|alignment scores first" apps/web
  --include="*.tsx" --include="*.ts"` was **five hits before, two after**. The
  two that remain are `initiatives-workspace.tsx:213` and `:261`, which describe
  **where a drafted initiative came from** — the heuristic read the scores — not
  a verdict rendered about a unit. `initiative-card.tsx:39`
  ("From alignment scores") and `initiatives-workspace.tsx:137,144` are the same
  provenance family; all five were opened and read, not matched by pattern.
  `lib/alignment/gap-priority.ts:3` carries the phrase in a code comment and
  renders on no screen.
  **Departure from the plan, found by mutation (3) below.** The plan's Tests
  block says to allowlist `initiative-card.tsx:39` by exact path. Its string is
  "From alignment scores" — lowercase, no "first" — so it matches **neither**
  banned literal, and the entry could never fire. It is dropped rather than
  carried, for the same reason `gap-priority.ts` is not listed: a dead
  allowlist entry reads as coverage that does not exist (`test-that-cannot-fail`).
  `initiatives-workspace.tsx` is the one real entry, and it earns it four times
  over (`:137`, `:144`, `:213`, `:261`).
- **`docs-match-behaviour` — the plan's step 5 is REFUSED on scope, not skipped
  quietly.** Step 5 asks for a docstring line on `_score_unit` in
  `services/api/alignment_router.py`. That file is gated — `services/**` in
  `.agenticframework/process-gates.json` — and is **outside this design's scope
  globs**, which on the API side are only `services/api/process_router.py`,
  `services/api/process_model_router.py` and `services/api/tests/**`. Checked
  with the gate's own matcher, not `fnmatch`:
  `pg._any("services/api/alignment_router.py", pg.design_scope(design))` →
  **False**. Widening a glob for one comment is the move this record has refused
  twice already (PB-116 and PB-117 each took their own design record), so the
  file is untouched and the gap is declared here instead. The user-facing half of
  `docs-match-behaviour` — what the screens say the number is — is satisfied; the
  server-side docstring is not, and nothing in this commit pretends otherwise.
  **Also corrected:** the design declares **17** scope globs, not the sixteen
  this record's header says. Counted with `len(pg.design_scope(text))`.
- `guards-must-be-able-to-fail` — OK, four mutations, each fired, each restored,
  `git diff` clean of all four: (1) the new test run **before** the renames went
  red naming exactly
  `components/alignment/alignment-workspace.tsx: alignment scores first` and
  `components/reality/reality-workspace.tsx: Alignment score`; (2) re-adding
  "Alignment score " to `reality-workspace.tsx` → red on that file alone;
  (3) emptying `PROVENANCE_ALLOWED` → red naming
  `components/initiatives/initiatives-workspace.tsx` against **both** banned
  literals, so the one allowlist entry is load-bearing rather than decorative —
  and this is the mutation that showed `initiative-card.tsx` would never have
  fired at all; (4) pointing the walk at
  a directory holding no `.tsx` → red on the ≥100 assertion
  (`walked 0 .tsx files, expected at least 100`), not a vacuous pass.
- `test-that-cannot-fail` — OK, and designed against it three ways. The
  `files.length >= 100` assertion runs **first** (117 `.tsx` under
  `apps/web/app` + `apps/web/components` today, counted with `find`), so a moved
  folder cannot read as a clean sweep. The allowlist is one **exact path** in a
  `Set`, never a pattern, so a new offender in a new file still fails. And the
  walk covers `app/` and `components/` only — **not** `lib/`, where this test
  lives: a guard that has to exempt itself is this lever's own example. The
  banned literals are concatenated at runtime for the same reason, so the file
  does not contain the strings it bans even if the roots are widened later.
  `lib/alignment/gap-priority.ts` is deliberately **not** allowlisted: it is a
  `.ts` outside the walk, and a dead entry would look like coverage it is not.
- `search-before-writing` — the test is at
  `apps/web/lib/alignment/score-vocabulary.test.ts`, **the path the plan names**,
  beside the two tests that already own that folder (`gap-priority.test.ts`,
  `feedback-label.test.ts`), and it reuses `nav-truth.test.ts`'s walk shape
  rather than inventing a helper. `npm test` globs `lib/**/*.test.ts`, which `sh`
  expands one level, so `lib/alignment/` is picked up — confirmed by the suite
  rising **179 → 180**.
- **The e2e selector moved in this commit**, as the plan requires:
  `apps/web/e2e/reality-scoped-edit.spec.ts:59` now expects
  `Capture completeness`. **Playwright was not run** — `ots-keycloak-1` is
  stopped and `sso-required` fails closed without Keycloak on 8081
  (`apps/web/playwright.config.ts:11-13`). The new string was instead confirmed
  visible on the Reality screen in a real browser (below), which is what that
  line asserts.
- `run-the-gates-ci-lists` — `ci-web.yml`'s three steps, extracted from the
  workflow and run as CI will: `npm test` **180 pass, 0 fail** exit 0;
  `tsc errors: 38 baseline: 38` exit 0; `eslint errors: 543 baseline: 543`
  exit 0. Neither ratchet moved, so `apps/web/ci-baseline.json` is unchanged.
  API suite with Postgres 5434 and Fuseki 3030 up: **401 passed** — no Python
  changed.
- `backlog-discipline` — nothing to archive.
  `grep -n "F7" docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md` returns **no
  hits**: F7 is a `docs/UI_REVIEW_2026-12-04.md` finding (`:462`) with no backlog
  row of its own, so there is no open row to remove and no archive entry to
  write. PB-109, which this slice points the word "alignment" at, stays **Open**
  and untouched — it is blocked on PB-108.

**Observed in the browser, pre-existing, not filed.** Every heatmap scope row is
a `<tr>` with `cursor-pointer` and an `onClick`, no `tabIndex` and no `role`:
`document.querySelectorAll('table a,table button').length` is **0**, so those
rows cannot be reached or activated from the keyboard. This predates S8 — the
slice changes one `<th>`'s text in that file and adds no control — and no slice
in this plan owns it. Recorded the way Pass 3 recorded the breadcrumb defect; no
id minted, because fixing it is not intended here.

**The three declared levers. S8 renames text on Gap Analysis and Reality, so
none is n/a this time.** Walked with `api` on 8000 (`/health` →
`{"status":"ok","fuseki":true,"postgres":"ok"}`) and `next dev` on 3001,
engagement `eng-a774560a`.

- `keyboard-and-screen-reader-operable` — **checked, with a limit stated.** All
  four changed nodes are non-interactive text: a `<span>`, a `<p>`, a `<th>` and
  a new `<p>`. The one that matters to a screen reader is the heatmap column
  header, and it is a real `<th>` inside `<thead>` — read out of the live DOM the
  header row is `["Scope", "Capture completeness", "Target", "Reality", "Rev",
  "Cost", "CX", "TTM", "Status", ""]` — so each score cell is now announced as
  "Capture completeness 0" rather than "Gap score 0". The new `<p>` in the detail
  panel sits immediately before the six bars in DOM order, so it is read before
  them, not after. **Limit:** this covers the text S8 changed. The rows'
  keyboard unreachability, recorded above, is **not** fixed, so this lever is not
  claimed for the heatmap as a whole.
- `works-at-real-viewport-sizes` — **checked at 1280x800 and 375x812**, both
  screens, nothing clipped, overlapped or scroll-trapped, and no page-level
  horizontal overflow at either size (`document.documentElement.scrollWidth ===
  clientWidth`: 1280/1280 and 375/375 on both routes). The string that grew most
  is the heatmap header, "Gap score" → "Capture completeness": at 1280 the table
  needs no inner scroll at all (`table.scrollWidth` 1230 = wrapper `clientWidth`
  1230), and at 375 it wraps to two lines inside its own `overflow-x-auto`
  wrapper without pushing the page wide. On Gap Analysis the replaced paragraph
  sits on one line at 1280 and wraps to two at 375, where S6's
  `flex-col sm:flex-row` row stacks and the "Compare against the loaded baseline"
  link goes full width — that row and that link are **kept**. On Reality the
  label measures 148px at x=33 inside a 375 viewport and reads
  "Capture completeness 0" as one unit in the wrapping strip.
- `matches-the-existing-component-language` — **checked.** No new primitive, no
  new spacing, no new colour. The replaced paragraph keeps
  `text-sm text-muted-foreground` verbatim; the new detail-panel line uses
  `text-xs text-muted-foreground`, the class the sibling labels in that same
  panel already use (`ListBlock`'s title, `:52`); the renamed `<th>` keeps
  `px-3 py-2 font-medium` and inherits the header row's existing
  `uppercase tracking-wide`, which is why it renders as CAPTURE COMPLETENESS.

**Next.js guide read:** `01-app/03-api-reference/01-directives/use-client.md`
(next@16.2.9), per `apps/web/AGENTS.md`. All four changed components already
carry `"use client"` at the top of the file; S8 adds static JSX text and no
state, no handler and no prop, so no client/server boundary moves and the
directive's serializable-props rule is not engaged. Declared rather than left to
inference.

## Sign-off

Covers **S4, S5, S6, S7 and S8**, cumulatively. S9–S15 have not landed under
this design; this block is rewritten as each lands.

```
Group 1 · DRY & shared code           [x] checked — S7 copies alignment/page.tsx's exact prop expressions rather than inventing a shape; S6's tests went into the existing nav-truth.test.ts; S7's into the new lib/shell/ the plan names; S8's into the existing lib/alignment/ beside gap-priority.test.ts, reusing nav-truth.test.ts's walk shape
Group 2 · Quality / safety            [x] checked — ci-web's ratchets have not moved across four UI slices (45/45, then 38/38 once PB-117 cleared seven TS7053; 543/543 throughout); the review route's fallback to the standard library is closed at the caller, not by weakening the fallback; S8 changes no behaviour at all — words on two screens, one e2e selector, one new test
Group 3 · Architecture / hygiene      [x] checked — four out-of-scope blockers surfaced and declared rather than folded in: PB-116 (closed), PB-117 (closed), the breadcrumb defect recorded in Pass 3, and S8's own step 5 refused on scope in Pass 5 (services/api/alignment_router.py is gated and outside this design's globs)
Group 4 · Process                     [x] checked — five slices, five commits, both trailers each; every departure from the plan recorded in the pass that made it, including the one step of S8 that did not land
Group 5 · Intuitive UI                [x] checked — S6 walked in a browser at two viewports; S7's before/after read off the running app (11 → 10); S8's three renamed strings read off Gap Analysis and Reality at two viewports each
Group 6 · Signal integrity            [x] checked — 28 mutations across the five slices, every one fired and was restored. S8 is this lever as a slice: one number meaning both "nothing documented" and "not aligned" is now named for what it measures
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path touched by any of the five slices

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable     [x] checked (S6, S7, S8) — S6: Present is a header tab stop with a
                                          visible ring, Enter navigated to /workshop. S7: the corrected
                                          count is inside the trigger's aria-label, so the wrong number
                                          was being read aloud; verified in the accessibility tree.
                                          S8: the renamed heatmap column is a real <th>, so score cells are
                                          announced "Capture completeness 0", and the new detail-panel
                                          sentence precedes the six bars in DOM order. All four nodes S8
                                          changed are non-interactive.
                                          n/a for S4 and S5 — neither renders anything.
                                          QUALIFIED (S8): the heatmap's scope rows are <tr> with onClick,
                                          no tabIndex, no role — 0 focusable elements in the table, so they
                                          cannot be reached by keyboard. PRE-EXISTING, not touched by S8,
                                          owned by no slice in this plan. Recorded in Pass 5, not filed.
  works-at-real-viewport-sizes            [x] checked (S6, S8) — 1280x800 and 375x812, nothing clipped or
                                          overlapped, no horizontal overflow (scrollWidth === clientWidth
                                          at both sizes on both S8 routes). S8's longest new string, the
                                          heatmap header, needs no inner scroll at 1280 (1230 = 1230) and
                                          wraps inside its own overflow-x-auto wrapper at 375.
                                          n/a for S4, S5, S7 — S7 changes no layout.
                                          QUALIFIED (S6): both new controls are 28px tall, under the
                                          44px touch guidance — the design system's size-sm, shared
                                          with every control beside them. Recorded, not filed.
  matches-the-existing-component-language [x] checked (S6, S7, S8) — no new primitive in any of them; S7's two
                                          lines are verbatim from a sibling route; S8 keeps
                                          text-sm text-muted-foreground on the replaced paragraph, reuses the
                                          panel's own text-xs text-muted-foreground for the new line, and
                                          leaves the renamed <th>'s classes untouched.

Tests added:           S4: test_every_called_workflow_exists
                       S5: + test_web_ci_runs_the_unit_gate, test_web_ci_baseline_is_readable,
                           test_no_gate_step_is_tagged_on_a_uses_step
                       S6: apps/web/lib/nav-truth.test.ts — four
                       S7: apps/web/lib/shell/engagement-route-props.test.ts — every engagement route
                           passes the function directory to AppShell
                       S8: apps/web/lib/alignment/score-vocabulary.test.ts — one,
                           "no screen calls the coverage total an alignment score"
Mutation-checked:      yes — 28 across the five slices, every one fired, every one restored, git diff
                       clean of all of them. S8's four are listed in Pass 5.
Fixtures re-pinned:    apps/web/ci-baseline.json (S5, new; unmoved by S6, S7 and S8 — S8 lowers no count).
                       .agent-rfc/fixtures/knowledge_graph.json rebuilt in each slice's own commit.
Gates run (S8):        ci-web.yml's three steps, as CI will run them:
                         Unit (npm test)                 180 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     543 / baseline 543 exit 0
                       API suite (Postgres 5434 + Fuseki 3030 up)           401 passed
                       bash .githooks/process-gate kg check                 green
                       the plan's grep row: "Alignment score" 3 hits → 1; with "alignment scores first",
                         5 → 2. What remains is the initiative-provenance prose the plan itself
                         allowlists by exact path, so the plan's literal "expect: no output" cannot
                         hold as written — see Pass 5.
Browser walk (S8):     next dev on 3001 + API on 8000, /health ok. eng-a774560a. Gap Analysis renders
                       "Least-documented units first — the score is capture completeness, not a purpose
                       verdict.", the heatmap column CAPTURE COMPLETENESS, and the detail-panel line
                       "All six terms measure how much is captured, not whether it serves the stated
                       purpose." Reality renders "Capture completeness 0". Both at 1280x800 and 375x812.
Not run:               Playwright — ots-keycloak-1 is stopped and sso-required fails closed without
                       Keycloak on 8081. NO e2e run is claimed for any of the five slices, S8's own
                       selector change included; the string it expects was confirmed in a real browser
                       instead.
Not done, declared:    S8 step 5 — the _score_unit docstring in services/api/alignment_router.py. The file
                       is gated and outside this design's scope globs (pg._any → False). It needs its own
                       design record, as PB-116 and PB-117 did. No behaviour depends on it.
Known red, declared:   PB-113 — tsc 38 / eslint 543 absolute counts. Ratcheted, not zeroed.
                       PB-109 — Open, blocked on PB-108. S8 reserves the word "alignment" for the verdict
                       PB-109 will hold; it does not build it.
                       The heatmap rows' keyboard unreachability (Pass 5), pre-existing and unfiled.
GitHub Actions:        still has executed nothing. Measure the lead with
                       `git rev-list --count origin/main..HEAD`; unpushed.
```
