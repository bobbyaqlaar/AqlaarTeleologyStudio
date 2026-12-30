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

## Pass 6 — findings: 0

**0 in the slice's files; one sibling and one e2e selector the plan does not
name, both folded in; one environment artifact that made a gate read red and is
not a regression.** Slice S9 (F8) —
`apps/web/components/process/process-workspace.tsx`,
`apps/web/components/process-model/process-model-workspace.tsx`,
`apps/web/e2e/process-actor-method.spec.ts`, and a new
`apps/web/lib/process/destructive-controls.test.ts`.

- `irreversible-needs-confirmation` — OK, and the point of the slice. Three
  controls wrote straight from a click with no dialog. Each now opens a confirm
  that names what is lost, and the write moved out of the click handler so only
  the dialog can reach it. `process-workspace.tsx`'s seed handler is lifted into
  `handleReplaceStepsFromDiagram`; the two trash buttons set a `pending…` object
  and nothing else.
- `grep-for-siblings` — **a third control the plan does not name, in a file S9
  already edits.** `process-model-workspace.tsx:879` is a `Trash2` button,
  `aria-label="Remove global"`, whose `onClick` called `onRemove(g.id)` — wired
  at `:638` to `processModelService.deleteGlobal(engagementId, streamType, id)`.
  The plan's own test is named *"every destructive process control is behind a
  confirm dialog"*; that name is false while this one is bare, so it is guarded
  here rather than left for a rename of the test. It is inside this design's
  globs. Found by grepping the file for `aria-label="Remove` and `delete`, not
  by reading the plan.
- **A second e2e selector that would have broken, also unnamed.**
  `apps/web/e2e/process-actor-method.spec.ts:46` asserted
  `getByRole("button", { name: "Refresh steps from diagram" })`. The plan's S9
  lists no e2e change at all. Updated in **this** commit, the way S8 handled its
  own selector, so S14's run does not go red for a reason that is not S14's. It
  only asserts visibility, so no confirm step was added to the spec.
- `docs-match-behaviour` — OK. "Refresh" promised a reload and performed a wipe.
  The control now reads **"Replace steps from diagram"**. Beyond the plan's step
  1, the two banner strings said the same false thing — `Steps refreshed from
  diagram.` and `Could not refresh steps from diagram.` — and are now "replaced"
  / "Could not replace". Renaming the button and leaving the toast would have
  left the lie on screen one second later.
- **PB-111's boundary respected.** `_seed_from_tasks`
  (`services/api/process_model_router.py:720`, called at `:835` and `:865`) is
  **not** touched. Its delete-before-write ordering is the F8 recovery gap and
  belongs to PB-111; S9 makes the trigger deliberate, which is the containment
  the plan asks for. No Python changed in this commit.
- **Departure from the plan's Tests block, and why.** The plan asks the test to
  assert that no destructive `onClick` sits on a `Button` outside a
  `DialogTrigger`/`Dialog` block. **This codebase does not use `DialogTrigger`
  for destructive actions.** Both precedents the plan sends you to —
  `scope/enterprise-functions-directory.tsx:204` and
  `scope/vertical-process-matrix.tsx:529` — use a controlled
  `<Dialog open={pending !== null} onOpenChange={…}>` with the trigger elsewhere
  in the tree; `grep -rln "DialogTrigger" apps/web/components apps/web/app`
  returns `ui/dialog.tsx` and `engagements/create-engagement-dialog.tsx` only,
  and the second is a create, not a destroy. Asserting that nesting would have
  been asserting a shape that does not exist. What the test asserts instead:
  each file wires a `<Dialog` and contains `cannot be undone`, **and** none of
  the three destructive service calls has an `onClick` within the 160 characters
  before it. That last one is stronger than the plan's fallback and it is the
  property the slice actually establishes. **The nesting itself was verified by
  reading the source and by clicking all three controls in a browser** — stated
  here because a test cannot hold it (`gate-integrity`).
- `guards-must-be-able-to-fail` — OK, **five** mutations, each fired, each
  restored, `git diff` clean of all five: (1) both tests red before the change —
  `process-workspace.tsx wires no Dialog` and `the control does not say Replace
  steps from diagram`; (2) `deleteStep` re-wired straight to its `onClick` →
  red; (3) `cannot be undone` dropped from the replace dialog → red naming that
  file; (4) `PROCESS` pointed at `lib/process/steps-empty-copy.ts` → red on the
  size guard, `read as 471 chars`, not a vacuous pass; (5) the button label
  changed to "Rebuild steps" with the dialog **title** left alone → red,
  `0 non-title occurrences`.
- **Mutation (5) is there because mutation (3)'s first attempt exposed a weak
  assertion of mine.** `Replace steps from diagram` occurs twice in the file —
  the button label and the dialog title `Replace steps from diagram?` — so a
  bare `includes` would have been satisfied by the title even with the button
  renamed. The test now subtracts the title's occurrences from the phrase's and
  asserts at least one remains. Found by the mutation refusing to apply, not by
  reading.
- `test-that-cannot-fail` — OK. `src()` asserts every file it reads is over
  10,000 characters before any assertion runs on its text, so a moved or emptied
  file fails loudly; mutation (4) proves it. The three destructive calls are
  listed by exact name and each is asserted still present, so deleting a call
  site fails rather than passing as "no offenders".
- `run-the-gates-ci-lists` — `ci-web.yml`'s three steps, extracted from the
  workflow and run as CI will: `npm test` **182 pass, 0 fail** exit 0;
  `tsc errors: 38 baseline: 38` exit 0; `eslint errors: 543 baseline: 543`
  exit 0. Neither ratchet moved; `apps/web/ci-baseline.json` unchanged. API
  suite with Postgres 5434 and Fuseki 3030 up: **401 passed**. The plan's grep,
  `grep -rn "Refresh steps from diagram" apps/web --include="*.tsx"`, returns
  **nothing** — this slice's done-when grep is satisfiable as written, unlike
  S8's. Widened to `*.ts` it returns two hits, both inside the new test's own
  negative assertion; the test reads the two component files, never itself, so
  nothing is exempting itself.
- `backlog-discipline` — nothing to archive.
  `grep -n "F8" docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md` returns **no
  hits**: F8 is a `docs/UI_REVIEW_2026-12-04.md` finding with no backlog row.

**Environment artifact that made a gate read red, recorded so the next session
does not chase it.** Run after a dev server has been up, `npx tsc --noEmit`
reports **42**, not 38, and the ci-web ratchet fails with
`type errors rose from 38 to 42`. All four extra errors are in
`.next/dev/types/validator.ts` (three `Cannot find name 'RouteHandlerConfig'`,
one `Cannot find name 'ge'`), a file `next dev` generates and `tsconfig.json`
explicitly includes via `.next/dev/types/**/*.ts`. Checked rather than assumed:
the sorted error sets with S9 applied and with `apps/web` and `services`
stashed are **identical**, so S9 adds none; `rm -rf apps/web/.next/dev/types`
returns the count to **38**. `.next/` is gitignored (`apps/web/.gitignore:17`),
so nothing dirties the tree. Run the ratchet before starting `next dev`, or
clear that directory first.

**The manual check the plan requires, and it was done.** `api` on 8000
(`/health` → `{"status":"ok","fuseki":true,"postgres":"ok"}`), `next dev` on
3001, engagement `eng-a774560a`, stream `o2c`, route
`/engagements/eng-a774560a/streams/o2c/process` — all three controls live on
that one screen, the two trash buttons on the **Steps** view and the replace
button on the **BPMN diagram** view.

- Seeded the stream from the baseline first: **140 steps**, 140 `Remove step`
  buttons, 0 dialogs open.
- **Remove step.** Clicking the first trash opened a dialog reading *"Remove
  step? Remove Gather current and historic order information from this process?
  Its actor, method and data-flow capture goes with it and cannot be undone."*
  — the step named, not a generic warning. **Cancel wrote nothing:** dialog
  closed, 140 buttons still on the page, and the API still reported
  `140 steps` for the stream. Re-opened and pressed **Remove step**: 140 → 139.
  A dialog whose confirm does not write would be worse than no dialog, so the
  write path was exercised too, not only the cancel path.
- **Remove global.** This control renders only when a global exists, and adding
  one through the UI needs an ontology concept, which this engagement has none
  of (Gap Analysis reports 0 concepts). A single `process_globals` row was
  inserted into the local dev Postgres to reach the control, and **deleted
  again afterwards** (`SELECT count(*) … → 0`). The dialog read *"Remove process
  global? Remove orderBacklog from this process? …and this cannot be undone."*
  **Cancel wrote nothing:** the row was still in the database afterwards.
- **Replace steps from diagram.** The control reads "Replace steps from
  diagram"; `Refresh steps` is gone from the rendered page. The dialog carries
  the plan's exact body text. **Cancel wrote nothing:** the API still reported
  `139 steps` and `1 global`. The confirm path was deliberately **not** fired —
  it wipes every method and parameter for the stream, and the two other confirms
  already demonstrate the dialog's confirm button writes.
- The dev engagement was returned to its prior state: re-seeded to **140 steps**,
  **0 globals**.

**The three declared levers. S9 adds two dialogs, guards a third control and
renames a button, so none is n/a.**

- `keyboard-and-screen-reader-operable` — **checked, by keyboard, on the running
  app.** The trigger is a real `<button>` with `tabIndex` 0. Focused it and
  pressed **Enter**: the dialog opened and focus moved inside it, onto
  **Cancel** — the non-destructive option takes focus, not the destructive one.
  Pressed **Escape**: the dialog closed and focus returned to
  "Replace steps from diagram". The dialog carries `aria-labelledby`, so its
  title is announced. **Stated rather than glossed:** the primitive sets no
  `aria-modal` attribute (`getAttribute('aria-modal')` is `null`); it is the
  app's existing `components/ui/dialog.tsx`, unchanged by this slice, and the
  two precedents have the same gap.
- `works-at-real-viewport-sizes` — **checked at 1280x800 and 375x812** with the
  dialog open. At 1280 it is 384x201 at (448, 300), fully inside the viewport,
  no page overflow. At 375 it is 343x241 at (16, 286), fully inside, no page
  overflow, and the footer stacks: Cancel and "Replace steps" each 311px wide
  and full width. Nothing clipped, overlapped or scroll-trapped at either size.
  **QUALIFIED:** those footer buttons are **32px** tall, under the 44px touch
  guidance — the same size-sm the app uses for every dialog footer, including
  the two precedents. Recorded, not filed, as S6's identical finding was.
- `matches-the-existing-component-language` — **checked.** No new primitive and
  no new pattern: the `pending… !== null` state, the `<Dialog open … onOpenChange>`
  shape, the `DialogHeader`/`DialogTitle`/`DialogDescription`/`DialogFooter`
  nesting, the outline Cancel and the `variant="destructive"` confirm are copied
  from `scope/enterprise-functions-directory.tsx:204-242`, which was read first.
  The one addition beyond that precedent is `disabled={busy}` on the confirming
  button, which the plan's step 3 asks for and which the precedent does not have.

**Next.js guide read:**
`01-app/01-getting-started/05-server-and-client-components.md` (next@16.2.9),
per `apps/web/AGENTS.md` — the relevant one here because S9 adds state and event
handlers, which that guide places in Client Components. Both files already carry
`"use client"` at the top, so the new `useState` and the dialog's handlers are
already on the client side of the boundary and nothing moves across it.

## Pass 7 — findings: 0

**0 outstanding. One defect found by clicking and fixed before this pass; one
step of the plan refused on scope and left undone; three residues named and
left where they belong.** Slice S10 (F6's reversible half, and PB-061's
confirmation) — `apps/web/components/initiatives/initiative-card.tsx`,
`apps/web/components/initiatives/initiatives-workspace.tsx`, and two new test
files, `apps/web/lib/initiatives/status-transitions.test.ts` and
`services/api/tests/test_initiative_status.py`.

- `irreversible-needs-confirmation` — OK. Dismiss wrote straight from the click
  (`initiatives-workspace.tsx:285`, `onDismiss={(item) => void
  handleStatus(item, "dismissed")}`). It now sets `pendingDismiss` and the only
  `handleStatus(…, "dismissed")` left in the file is inside the dialog's confirm
  handler — asserted by count, not by presence, and the index check pins it
  after `<Dialog`. Accept and the two return-to-draft controls are not gated:
  they destroy nothing, and gating a reversible action teaches people to click
  through dialogs.
- `no-double-submit` — OK, and verified rather than assumed. The write is still
  guarded by `setBusyId(initiative.id)`, the card still takes `busy`, and the
  dialog adds a second guard: the confirming button is `disabled={busyId !==
  null}` and the handler reads `pendingDismiss` into a local, clears the state,
  then writes — so a second click within the same frame finds `null` and writes
  nothing.
- `when-the-fallback-fails` — PARTLY EXERCISED, and said so. The `catch` arm of
  `handleStatus` is untouched by this slice: a failed write still sets the error
  banner and leaves the card at its old status, because `setInitiatives` only
  runs on success. `STATUS_BANNER[status]` cannot be `undefined` — `status` is
  the argument this component passed, never the server's echo. **Not clicked:**
  no failing write was forced against the running app, so the error path is
  verified by reading only.
- `ambiguous-signals` — OK, and this is the half the plan calls out. The banner
  branched on `status === "accepted" ? … : …`, so a restore would have reported
  "Dismissed". It now reads from `STATUS_BANNER`, a `Record<SolutionStatus, …>`:
  a fourth status fails to compile rather than inheriting a third's wording.
  Confirmed on the running app — restoring read
  `Restored "Raise alignment across 6 processes" to draft.`
- `matches-the-existing-component-language` — **ONE FINDING, FOUND BY CLICKING,
  FIXED.** The dialog's description was first written as a ternary with a prose
  fallback for the frame after `pendingDismiss` goes null. Cancelling showed it:
  the sentence visibly changed to "The initiative leaves the active portfolio…"
  during the close animation. Both house precedents
  (`scope/enterprise-functions-directory.tsx:215-218` and S9's own
  `process-model-workspace.tsx:695-698`) instead interpolate
  `{pending?.label}` into a `<span>`, which degrades to a blank, not to
  different prose. Rewritten to match. The test file does not pin this; the
  review did, by clicking.
- `grep-for-siblings` — ran, and it changed the slice. The plan's step 4 sends
  you to `components/alignment/solution-option-card.tsx`. **That file holds no
  status gate at all**: it passes `status` and `canEdit` to `DraftActionCard`
  (`:70-76`), and the gate is `components/shared/draft-action-card.tsx:64`.
  `components/shared/**` is outside this design's 17 globs
  (`pg._any` → False), so the sibling is **left unchanged and declared**, which
  is the escape hatch the plan's own step 4 provides. `grep -rn
  "DraftActionCard" apps/web` finds exactly one user.
- `gate-integrity` — the refusal above is the fourth of its kind under this
  design and the second this week; no glob was widened. Also left alone:
  `services/api/solutions_router.py` (OUT) and `components/ui/dialog.tsx` (OUT),
  both read and imported from, neither edited.
- `test-that-cannot-fail` / `guards-must-be-able-to-fail` — ten mutations, every
  one fired, every one restored, `git diff` clean of all of them afterwards:
  1. the old gate `canEdit && initiative.status === "draft"` put back →
     *the card still gates every control on status === draft (F6)*
  2. `Record<Exclude<SolutionStatus, "draft">, string>` → `Record<string,
     string>` → *the label map is not keyed on SolutionStatus*
  3. `dismissed: "Restore"` → `"Undo"` → *the card does not bind dismissed to
     "Restore"*
  4. `onDismiss` pointed back at `handleStatus` → *the dismiss click still
     writes straight from the card*
  5. the dialog title shortened → *no dismiss confirmation title*
  6. "cannot be edited" → "cannot be undone" → *the dialog does not say what
     stays fixed*
  7. the draft banner replaced with the dismissed wording → *no banner branch
     for a restore*
  8. a fourth member added to `SolutionStatus` → *"merged" is in SolutionStatus
     and this test names no control for it* — which is the single-source parse
     doing its job
  9. the same fourth member, against `tsc` rather than the test → `TS2741` in
     **both** files, `initiative-card.tsx(44,7)` and
     `initiatives-workspace.tsx(51,7)`. The exhaustiveness claim is the type
     system's, so it was checked with the type system
  10. `OPTION_STATUSES - {"draft"}` on the initiative endpoint → the API test
      fails `assert 400 == 200` on both restore paths
  Mutation 4 matters twice: the assertion it proves had been **loosened** after
  the implementation landed, because the first version scoped the "no write"
  check to the whole `<InitiativeCard>` element and so caught `onAccept`. A
  corrected assertion is worth nothing until it has been shown to fail.
- `search-before-writing` — `apps/web/lib/initiatives/` did not exist; it does
  now, one level deep, which is as deep as `tsx --test lib/**/*.test.ts` reaches
  under `sh`. The API test went into `services/api/tests/` beside
  `test_step6_initiatives.py` and reuses that file's harness shape rather than
  inventing one.
- `backlog-discipline` — PB-061's row says what landed and what did not. The
  owner's decision (required category **plus** required free text,
  `docs/PRODUCT_BACKLOG.md:464`) needs a reason field
  `set_initiative_status` does not have, so **only the confirmation shipped**
  and the row stays Open. No reason field was invented and the row was not
  closed. PB-110's existing row already said S10 would close the reversible
  half; that sentence is now true and is dated.
- `docs-match-behaviour` — one residue named, not fixed:
  `draft-action-card.tsx:23` calls itself "Shared Accept/Dismiss card chrome for
  initiatives **and** solution options", but the initiative card has never used
  it. Out of scope with the file itself. Its `:40` `border-emerald-500/40` would
  trip `lib/shell-type.test.ts:15`'s hue regex if the file were added to that
  test's list; it is not in the list, and adding it is not S10's business.
- `aggregates-name-their-scope` — n/a. S10 computes no total.
- `one-verdict` — n/a. No status is derived from two sources here; the row's
  `status` column is the only one.

**An F7 residue, found by clicking, out of scope and declared.** The linkage
panel renders each process as `Alignment 0/100`. That string is not UI copy —
it is `link.role`, built server-side at
`services/api/initiative_draft.py:181`, `f"Alignment {…}/100"`. S8 renamed the
headline score to "Capture completeness" on Reality and Gap Analysis but its
grep could not see this one, which is a different literal in a different
language. `initiative_draft.py` is **outside** this design's globs. Left for
F7's own record (PB-109), not folded into S10.

**One shared-component behaviour worth recording.** At 375px the house
`DialogFooter` stacks `flex-col-reverse`, which puts the destructive button
**above** Cancel. That is `components/ui/dialog.tsx`'s own behaviour, shared by
every confirm in the app including S9's three, and out of scope here. Noted,
not filed.

**A fixture trap this slice hit.** `.agent-rfc/fixtures/knowledge_graph.json`
records a `last_modified` per file. Mutation testing rewrites a file and
restores its *content*, but the mtime stays bumped — so a `kg check` after a
mutation run proposes timestamp churn on files the commit does not change
(`solutions_router.py` and `lib/types/index.ts` here). Both mtimes were set back
to the values the fixture already held before regenerating, so the committed
fixture records only the two files S10 actually edits and the two it adds.
Related, and a correction to a standing note: `kg check` rewrites the fixture
**even on a green run**, not only on a stale one.

**Next.js guide read:**
`01-app/01-getting-started/05-server-and-client-components.md` (next@16.2.9),
per `apps/web/AGENTS.md` — the same one S9 needed and for the same reason: S10
adds `useState` and `onClick` handlers, which that guide places in Client
Components. Both files already carry `"use client"`, so nothing crosses the
boundary and no new `"use client"` was added.

## Pass 8 — findings: 0

**0 outstanding. One hole in the slice's own guard found by a SURVIVING
mutation and closed; one flattener named and deliberately not blocked; one
import across a scope boundary, declared.** Slice S11 (F2, containment half) —
`services/api/process_model_router.py`,
`apps/web/components/process-model/process-model-workspace.tsx`,
`apps/web/components/process/process-unified-workspace.tsx`,
`apps/web/lib/types/index.ts`, and three new test files.

- `single-source-of-truth` — OK. `bpmn_non_representable_nodes` reads the BPMN
  namespace from `bpmn_utils._BPMN_NS` rather than restating it. That is an
  import of a private name across modules, which is a smell; the alternative
  was a second copy of the namespace string, and `bpmn_utils.py` is **outside**
  this design's globs so a public alias could not be added there. Declared
  rather than hidden.
- `one-catalog` — OK. The decision lives in ONE place, server-side, and the
  screen only renders the verdict. Nothing re-derives "can these steps be
  edited" in TypeScript; `stepWritesBlocked` is `!model.stepsEditable` and
  nothing else. A client-side copy of the XML rule was the obvious shortcut and
  was not taken.
- `out-of-order-and-repeated` — OK. The guard reads the stored diagram on every
  `_build_response`, so it is correct after an out-of-band `PUT` to
  `/api/v1/process/{engagement}/{stream}` as well as after a step edit, and it
  holds no cached verdict to go stale. Both endpoints that return
  `ProcessModelResponse` — `get_process_model` (`:495`) and `validate` (`:505`)
  — carry it, because it is computed in the builder they share.
- `failure-is-not-a-result` — OK, and the three states read differently, as the
  plan requires. **Not loaded** is the existing `WorkspaceLoadSwitch`
  (`process-model-workspace.tsx:298-302`), which renders instead of the
  workspace. **Editable** shows no banner. **Blocked** shows a `warning`
  StatusBanner carrying the server's own sentence, which names the offending
  element by tag and says where to go. A fourth state was added that the plan
  does not list: a stored diagram that will not parse gets its own sentence
  ("could not be read"), because "we cannot read your diagram" and "your
  diagram has a gateway" are different facts.
- `guards-must-be-able-to-fail` — **13 mutations. Twelve fired. ONE SURVIVED,
  and that is the finding of this pass.**
  1. `exclusiveGateway` added to `_STEPS_CAN_HOLD` → `assert [] ==
     ['exclusiveGateway']`
  2. `_NOT_FLOW_NODES` emptied → `assert ['laneSet'] == []` — the trap the plan
     warns about, now pinned by a test
  3. the guard hard-wired to `return []` → 4 of 6 fail
  4. the `ET.ParseError` branch opened instead of closed → the fail-closed test
     fires
  5. an empty diagram made to block → `assert ['unreadable'] == []`
  6. `steps_editable=True` hard-wired in `_build_response` → the wiring test
     fires with `assert True is False`
  7. `stepsDisabled = busy` (the blocked term dropped) → fires
  8. `GlobalsPanel` moved onto `stepsDisabled` → fires. Over-blocking is a
     failure too: globals cannot flatten anything
  9. the reason replaced with `undefined` → fires
  10. the caption reverted → fires
  11. **the step-delete trigger put back on bare `busy` → SURVIVED.** The first
      version of the web test asserted `stepsDisabled` appeared at least nine
      times. Ten minus one is nine, so a control could be un-gated without the
      count moving. Replaced with a per-control window scan over eight named
      step-writing handlers, which fires. **Tightening it exposed a real hole:
      the free-text output-binding `<Input>`
      (`process-model-workspace.tsx:529-537`) had NO `disabled` prop at all, so
      it was writable on a blocked diagram — and was not even gated on `busy`.
      Now `disabled={stepsDisabled}`.** The slice shipped a guard with a hole in
      it until a surviving mutation said so.
  12. the output field un-gated again → now fires
  13. "Seed from baseline" un-gated → fires
- `search-before-writing` — `bpmn_utils.py` was opened before anything was
  written. It exposes `extract_tasks` and `extract_baseline_task_units` only;
  its ElementTree walk is private and returns tasks. There is **no**
  all-flow-nodes parser to reuse, so the guard adds a walk but no second parser
  and no regex of its own.
- `test-that-cannot-fail` — the plan asks for `test_the_guard_can_fail`, which
  asserts the linear and gateway cases return *different* values; it is in the
  file. It is not treated as a substitute for mutating the guard, and mutation
  3 is what proves it.

**Which controls the guard disables, and which it deliberately does not.**
`add_step` (`:541`), `update_step` (`:582`) and `delete_step` (`:614`) each call
`_persist_generated_bpmn`, and so does `_seed_from_tasks` (`:793`). `add_global`
(`:635`) and `delete_global` (`:663`) **do not**. The Steps tab therefore
disables add, move, delete, both output-binding controls, both problem-fix
buttons and "Seed from baseline", and leaves the globals panel and the
read-only "Apply & check" alone. Over-blocking was mutation-tested (8).

**A flattener this slice does NOT block, named rather than left silent.**
"Replace steps from diagram" in `components/process/process-workspace.tsx` runs
`seed_from_process` (`:844`) → `_seed_from_tasks` → `_persist_generated_bpmn`,
so on a branching diagram it destroys exactly what this guard protects. It was
left unblocked on purpose: it is also the only way to resync steps after
editing the diagram, so refusing it would leave a gateway diagram unable to
update its steps at all. That is a product decision, not a fix, and it belongs
with **PB-111**, whose row now carries it. S9's confirm dialog on that button
warns about deleted step capture but says nothing about the diagram; that
wording is PB-111's to correct, not this slice's. The slice's test names claim
only what they check — the guard, and the screen acting on it — so nothing here
is named for work it did not do.

**Not touched, as step 4 requires.** `_persist_generated_bpmn` (`:698-717`) and
`_seed_from_tasks` (`:720`) are unchanged: no id map, no carry-across. S11
**refuses the edit; it does not preserve anything**, and this Sign-off must not
be read as recovery. `docs/PRODUCT_ARCHIVE.md:180` records the Steps→BPMN write
(PB-022) as intended behaviour, so changing it is a contract decision.

**Verified on a cold machine, which no slice since S4 could claim.**
`services/api/tests/conftest.py` only fixes `sys.path`, and `db.py:37`'s
`create_engine` is lazy, so the six guard tests import the router and run with
no database. Measured, not reasoned: with
`OTS_DATABASE_URL=postgresql+psycopg://nobody:nobody@127.0.0.1:1/nope`,
`pytest services/api/tests/test_bpmn_step_guard.py -q` → **6 passed**. The two
wiring tests are in a separate file precisely so that claim stays true of this
one.

**Next.js guide read:**
`01-app/01-getting-started/05-server-and-client-components.md` (next@16.2.9),
per `apps/web/AGENTS.md`. S11 adds no hook and no handler — it reads two fields
already on a client component's state and passes a boolean to `disabled`. Both
files carry `"use client"` already; nothing crosses the boundary.

## Pass 9 — findings: 0

**0 outstanding. One contradiction in the plan resolved and recorded; one
sibling the plan does not name, fixed; one grep in the plan's own done-when
that the plan's own step 1 would have broken, kept satisfiable; one mutation
that did not mutate.** Slice S12 (F13, F14) —
`apps/web/lib/constants/navigation.ts`,
`apps/web/components/shell/engagement-stepper.tsx`,
`apps/web/app/engagements/[id]/review/page.tsx`, and two tests added to the
existing `apps/web/lib/nav-truth.test.ts`.

- `docs-match-behaviour` — the point of F13, and the plan contradicts itself
  on it. Step 1 asks for the label `"Review & Approve"`; the screen's own title
  was `"Review and approve"`; and the plan's first test asserts the two are
  EQUAL. They were not, so the test as specified fails the moment step 1 lands.
  **Resolved by changing the page title to `"Review & Approve"`**, not the
  label: every other stepper label is Title Case with an ampersand
  (`"Scope & Directory"`, `"Data Model & Graph"`), and `app/engagements/**` is
  in scope. Verified on the running app — the `<h1>` reads `Review & Approve`
  and the step 7 chip reads `7Review`.
- `intuitive-journey` — F14. Step 7 was enabled unconditionally alongside step
  1, so it was the one step a consultant could jump to from an engagement with
  no scope at all, landing on a review queue with nothing in it. It now gates
  on `scopeReady` like steps 2–6.
- **A sibling the plan does not name, and the fourth slice running to have
  one.** Step 6's `continueLabel` was `"Continue to Sign-Off"`
  (`navigation.ts:83`) — the Continue button at the bottom of the Initiatives
  screen, which was on screen during S10's walk. Renaming step 7 and leaving it
  would have left the footer promising a screen the stepper no longer has. It
  is now `"Continue to Review"`, pinned by the first test against step 7's own
  `shortLabel` so the two cannot drift apart again, and seen on the running app.
- **The plan's done-when grep would have failed against the plan's own step 1.**
  Step 1 asks for a comment naming PB-105 and saying the name goes back to
  `"Sign-Off & Handoff"`; the done-when then requires
  `grep -n "Sign-Off & Handoff" apps/web/lib/constants/navigation.ts` to return
  nothing. Writing the literal in the comment satisfies one and breaks the
  other. **Resolved in favour of the grep:** the comment names PB-105, says the
  wording reverts, and points at PB-105's backlog row, which now carries the
  three exact strings to restore. Nothing is lost and the done-when is
  satisfiable as written. (Unlike S8's grep, which was unsatisfiable against its
  own allowlist and was declared rather than fixed.)
- `one-catalog` / `search-before-writing` — the enabled rule was inline in the
  stepper and therefore untestable. It is now
  `isWizardStepReachable(step, { scopeReady, isCurrent })` in `navigation.ts`,
  beside the other navigation rules; the stepper calls it and holds no copy.
  The test exercises it over all seven steps, which is what the plan asks for
  and what an inline expression could not support. The tests went into
  `lib/nav-truth.test.ts`, not the `lib/constants/navigation.test.ts` the plan
  names: **that file does not exist**, and neither does any stepper or shell
  test file (`ls apps/web/lib/*nav*.test.ts apps/web/lib/constants/*.test.ts`
  → `value-streams.test.ts`, `nav-ia.test.ts`, `nav-truth.test.ts`). This is
  the same call S6 made, for the same reason; the test NAMES are the plan's.
- `test-that-cannot-fail` — the reachability test asserts
  `WORKFLOW_STEPS.length === 7` **first**, so an emptied array cannot satisfy
  the loop vacuously, and it compares the reachable set to `["scope"]` **by
  name**. "Exactly one is enabled" is also true of the wrong one; this is the
  lesson of S9, S10 and S11 applied before the fact rather than after.
- `guards-must-be-able-to-fail` — ten mutations, all fired:
  1. the label reverted → *the stepper promises one screen and the screen calls
     itself another*
  2. the page title reverted → same assertion, from the other side
  3. the `handoff` step key renamed → 2 tests fail
  4. step 6's label reverted → *step 6 still promises a different screen than
     "Review"*
  5. the rule hard-wired to `true` → the reachable set is all seven
  6. `|| step === "handoff"` put back → the reachable set is two
  7. the stepper restating the rule inline instead of calling it → fires, so
     the export cannot become decoration
  8. step 7's entry removed from `WORKFLOW_STEPS` → `expected: 7, actual: 6`,
     3 tests fail
  9. `isCurrent` dropped from the rule → fires
  10. `scopeReady` dropped from the rule → fires
  **Mutation 8 had to be run twice.** The first attempt commented out the
  opening brace of the entry, which left a valid array element and changed
  nothing — it reported "survived", and the honest reading was that the
  *mutation* had failed, not the test. Re-run as a real deletion of the entry,
  it fires. A mutation that does not mutate proves nothing in either direction.

**The gated state is not reachable through ordinary use, and that is worth
knowing.** `scope_done` is `bool(loaded)` — active streams with a loaded
baseline (`engagements_router.py:1018`) — and creating an engagement seeds and
loads baselines, so every engagement in the dev database reads `scope: true`
from the moment it exists. The API also refuses a config with no enabled stream
(`"valueStreams must include at least one enabled stream"`, HTTP 422). The
state was produced legitimately by configuring a throwaway engagement with a
single **custom** stream enabled and `autoLoadTemplates: false`: a custom
stream has no baseline, so `loaded` is empty and `scope` is false. F14's
practical blast radius is therefore small — but the gate is still the correct
rule, and it is now the same rule for all six downstream steps instead of five.

**What the gating change does NOT reach, stated rather than implied.** It gates
the stepper **chip** only. `wizard-footer.tsx`'s Continue is governed by its own
`effectiveDisabled` (`:69`, `continueDisabled || continueBusy || needsStream`)
and does not consult `scopeReady`; it was read and left alone, because the
footer is the sequential path — you reach step 7 from step 6 — while the chip is
the jump. Nothing about the footer changed in this slice.

**A case-sensitive grep of my own that missed three hits, and why they stay.**
`grep -rn "Sign-Off"` over `apps/web` returns nothing, but
`grep -rni "sign-off"` finds `review-workspace.tsx:194` ("resubmit until
sign-off") and `review-summary-cards.tsx:22,32` ("Awaiting stakeholder
sign-off"). Those describe the **activity** on that screen, which genuinely is
stakeholders signing off artefacts; F13 was about the step being NAMED for a
sign-off and handoff package that does not exist. They are correct and are left.
Recorded because the first grep read clean and a later reader would repeat it.

**Next.js guide read:**
`01-app/01-getting-started/05-server-and-client-components.md` (next@16.2.9),
per `apps/web/AGENTS.md`. The review page is an async Server Component and
stays one — S12 changes a string prop on it and adds no hook, handler or
`"use client"`. The stepper is already a Client Component and keeps its one
`useState`; the rule it now calls is a pure function with no React in it, so it
is safe on either side of the boundary.
## Pass 10 — findings: 0

**0 outstanding. One struck step verified done and left alone; one Tests bullet
of the plan's declared moot rather than written; one test floor the tree cannot
meet, moved and said so; three plan anchors stale and one self-contradictory,
re-verified against the files; one sibling the plan does not name, fixed.**
Slice S13 (F16, F17) — `apps/web/components/workshop/workshop-workspace.tsx`,
`apps/web/components/process-model/process-model-workspace.tsx`, and three new
files: `apps/web/lib/workshop/rails.ts`,
`apps/web/lib/workshop/rails.test.ts`,
`apps/web/lib/a11y/icon-button-labels.test.ts`.

**Step 1 (F15 / PB-063) is struck in the plan and is genuinely done. Verified,
not touched.** `git log --oneline -1 -- apps/web/lib/workshop/key-intent.ts` →
`b667baa fix: leave Space and the arrows to the focused control`.
`key-intent.ts` (2740 bytes) and `key-intent.test.ts` (5505 bytes) are both on
`main`, and the handler calls `workshopKeyIntent` at
`workshop-workspace.tsx:192` with `preventDefault` after it at `:196`. PB-063 is
already archived at `docs/PRODUCT_ARCHIVE.md:179`, dated 2026-11-25, and appears
in `docs/PRODUCT_BACKLOG.md` only as the closed R-17 row at `:309-312`. Nothing
was re-archived and nothing was re-opened.

**The plan's own evidence bullet for that handler is stale and is not quoted as
current.** It describes `:185-205` as exempting only
`target.tagName === "TEXTAREA"` and `"INPUT"`. That is the pre-`b667baa` code.

**The plan's first Tests bullet is moot, and writing it would have been a third
and fourth copy.** It asks for the keydown predicate to be extracted into an
exported pure function under `apps/web/lib/workshop/` and tested in a new
`key-handler.test.ts`. That extraction IS `key-intent.ts`, and
`key-intent.test.ts` already covers it. A second predicate beside it is what
`no-redundant-artifacts` and `search-before-writing` exist to stop, and the
design's own Problem section says S13 implements F16 and F17 only. **Declared,
not written.**

**The third test's floor is impossible and was moved.** The plan says to assert
the `<Button size="icon"` match count is `>= 10` under
`apps/web/components/**`. Measured with a brace- and string-aware scan of each
`<Button …>` opening tag over every `.tsx` under `components/`, the real count
is **5**, of which exactly **one** lacked `aria-label`:

```
size=icon buttons: 5 | without aria-label: 1
   components/process-model/process-model-workspace.tsx:918
```

A `>= 10` floor is red on arrival, which is the `check-that-fires-on-everything`
failure in reverse — a floor the code cannot reach is not a guard, it is a
permanently broken test. The floor shipped is **`>= 4`**: well under the real 5
so an added sibling does not break it, well over zero so a broken walk or a
broken tag scan still reads as broken. A second assertion pins the sweep's own
reach at `files >= 40` for the same reason.

**No allowlist was written.** The plan allows one "by exact path only, with a
reason". Nothing in the tree needs one, and an entry that can never match is a
lie rather than insurance.

**Three of S13's anchors had moved and one bullet contradicted another.** All
re-verified by opening the file:

| The plan says | The file says |
|---|---|
| F17 at `process-model-workspace.tsx:827-829` | **`:918`** — the `X` that removes a method parameter |
| "the Ask rail is `:794`" and, next bullet, "`:797` Ask rail" | **`:794`** — `hidden w-80 … xl:block` |
| parking lot `:814-822` | `{showParkingLot ? (` at **`:811`**, its `<aside className="w-80 …">` with no breakpoint at **`:812`** |
| agenda rail `:684` | `:684` — correct, `hidden w-56 … lg:block` |

F17's four siblings in that same file — `:474` `"Move up"`, `:479`
`"Move down"`, `:482` `"Remove step"`, `:976` `"Remove global"` — all carry
labels, so the omission reading is right and `aria-label="Remove parameter"` is
the house style, not a new one.

**The sibling the plan does not name, and the fifth slice running to have one.**
F16 names only the Ask rail (`xl:block`, hidden below 1280px). The **agenda
rail** had exactly the same defect one breakpoint lower — `lg:block`, hidden
below 1024px, with no control anywhere that could bring it back. Fixing the Ask
rail alone would have left the presenter with one reachable rail and one
unreachable one at 1024px, which is the same defect with a different number.
**Both are fixed**, and so is the parking lot, which was already toggle-only.

**The rule is one pure function, not three class strings in a component.**
`lib/workshop/rails.ts` holds `railVisibilityClass(rail, opened)` and
`nextOpenRail(opened, clicked)`; the component holds no breakpoint at all and no
copy of the rule (`one-catalog`, `single-source-of-truth`). `grep -rn 'hidden
[a-z0-9]*:block' apps/web/components apps/web/app --include='*.tsx'` now returns
**nothing** — the presenter was the only screen with that pattern and no longer
has it.

**Mutual exclusivity is exactly what the plan asks for, and no wider.** At most
one rail is OPENED by hand; an opened rail is on screen at every width; a rail
that is not the opened one yields until `2xl` (1536px), where there is room for
the defaults. With **nothing** opened every rail keeps precisely the behaviour it
had before this slice — agenda from `lg`, Ask from `xl`, parking lot never — so
the slice adds an entry point without taking one away. Pinned by
`test("with no rail opened each rail keeps the width it had before")`.

**A behaviour change worth naming: `ParkingLotPanel` is now always mounted.** It
was `{showParkingLot ? <aside>…</aside> : null}` and is now an `<aside>` whose
visibility is a class, like its two siblings. Its one piece of state is a
`draft` string (`parking-lot-panel.tsx:22`), which now survives closing and
re-opening the rail instead of being discarded — better for a facilitator
mid-sentence, but a change, and recorded as one. While hidden the rail computes
`display: none`, so its textarea is out of the tab order and out of the
accessibility tree; measured in the browser, not assumed.

**QUALIFIED, and declared rather than papered over: `aria-pressed` reports
PINNED, not ON SCREEN.** Each toggle carries `aria-pressed={openRail === …}`.
That is true of the control — the rail is pinned open or it is not — but at
1440px with nothing pinned, the agenda and Ask rails are both on screen while
both toggles read `aria-pressed="false"`. Making the attribute mean "on screen"
needs the viewport measured in JavaScript, which this slice deliberately does
not add; the alternative, dropping the attribute, would announce no state at all
in the case the slice exists to fix. Kept, and named here so a later reader does
not have to rediscover it.

**The sweep's limit, stated in the test rather than implied.** It sees only
`<Button size="icon"`. An icon-only control written as a bare `<button>`, or as
`<Button className="size-8">`, is invisible to it, and
`components/ui/button.tsx:28` is where `icon` is DEFINED (`size-8`) — it
contributes no match. `grep-for-siblings` over the residue the sweep cannot see:
a brace-aware scan for `<button>` elements whose rendered body is icons only and
whose opening tag has no `aria-label` returns **0** across
`apps/web/components/**`, so the sweep's blind spot is empty today. The test's
name is about the icon-only `Button`s it can see.

`guards-must-be-able-to-fail` — **25 mutations, 25 fired, 0 survived, and every
one of the 25 was confirmed to change the file before it was run** (trap: S12
had one that reported "survived" because the mutation left the source
unchanged). Every assertion in both new files is covered; where one production
expression serves three readings, that is said rather than hidden.

| # | mutation | the assertion that fired |
|---|---|---|
| M1 | `railVisibilityClass` opened branch returns `hidden xl:block` for `ask` | `('ask','ask') === 'block'` → got `'hidden xl:block'` |
| M2 | same, `hidden lg:block` for `agenda` | `('agenda','agenda') === 'block'` |
| M3 | same, `hidden` for `parkingLot` | `('parkingLot','parkingLot') === 'block'` |
| M4 | `workshop-workspace.tsx` replaced by an 8-byte stub | *read as 8 chars* — the vacuous-read guard |
| M5 | the Ask header `Button` deleted | *no header toggle for the ask rail* |
| M6 | the Agenda header `Button` deleted | *no header toggle for the agenda rail* |
| M7 | parking-lot `onClick` calls `setOpenRail` direct, not `toggleRail` | *no header toggle for the parking lot* |
| M8 | a fourth `railVisibilityClass(` call added | *expected all three rails to delegate* — 3 vs 4 |
| M9 | `xl:block` put back on the Ask aside's literal classes | *the ask rail still hard-codes xl:block* |
| M10 | `lg:block` put back on the agenda aside | *the agenda rail still hard-codes lg:block* |
| M11 | the non-opened return drops `hidden` | *agenda is on screen below 2xl while ask is open: 2xl:block* |
| M12 | the non-opened return becomes `hidden xl:block` | *agenda comes back at xl:block while ask is open* |
| M13 | `DEFAULT_AT.agenda` `"lg"` → `"xl"` | `('agenda',null) === 'hidden lg:block'` |
| M14 | `DEFAULT_AT.ask` `"xl"` → `"lg"` | `('ask',null) === 'hidden xl:block'` |
| M15 | `DEFAULT_AT.parkingLot` `null` → `"lg"` | `('parkingLot',null) === 'hidden'` |
| M16 | `WORKSHOP_RAILS` reordered | the array compared by name |
| M17 | `nextOpenRail` returns `opened` instead of `clicked` | `(null,'ask') === 'ask'` → got `undefined` |
| M18 | `nextOpenRail` keeps the open rail when another is clicked | `('agenda','ask') === 'ask'` → got `'agenda'` |
| M19 | `nextOpenRail` always returns `clicked` | `('ask','ask') === null` → got `'ask'` |
| M20 | the sweep's extension filter changed to `.no-such-ext` | *the sweep read only 0 .tsx files* |
| M21 | the sweep's needle changed to `size="iconx"` | *the sweep found 0 icon-only Buttons* |
| M22 | `aria-label="Remove parameter"` removed again | the unlabelled list is `['…process-model-workspace.tsx:918']`, not `[]` |
| M23 | `process-model-workspace.tsx` replaced by an 8-byte stub | *read as 8 chars* |
| M24 | that `Button` changed from `size="icon"` to `size="sm"` | *process-model icon Buttons* — 5 vs 4 |
| M25 | the label changed to `"Remove param"` | the five labels, compared by name |

`nextOpenRail` is a single expression, so its nine assertions fire in three
groups of three (M17, M18, M19); inside a group the three differ only in which
rail they name. The same is true of M1–M3, which are three rail-specific
mutations of one line, written that way precisely so each of the three
assertions could be shown firing alone.

**`next build` cannot run on this tree, and ci-web does not ask it to.** The
build was attempted to confirm Tailwind emits the new `2xl:block` utility —
`grep -rn '2xl:' apps/web/{components,app,lib}` returns nothing outside
`rails.ts`, so it is a literal this repository has never had. The build fails
type-checking at
`app/engagements/[id]/connectors/page.tsx:37` — *Type 'string[]' is not
assignable to type 'ValueStreamType[]'* — which is one of the 38 ratcheted
errors of **PB-113**, in a file this slice does not touch. `ci-web.yml` runs
`npm ci`, `npm test` and the two ratchets and **no** `next build`, so nothing
regressed; the gate is the ratchet. The Tailwind question was answered on the
running dev server instead, which is the stronger evidence anyway: at 1536px
with the parking lot pinned, the agenda aside carrying `hidden 2xl:block`
measured **224px, `display: block`**, so the utility is generated and matches.

**Next.js guide read:**
`01-app/01-getting-started/11-css.md` (next@16.2.9), per `apps/web/AGENTS.md`.
It confirms this app's styling contract — Tailwind v4 through
`@import "tailwindcss"` in `app/globals.css:1` with no `content` array and no
`tailwind.config.*` in the tree, so class literals are picked up by Tailwind's
own source scan wherever they live. That is why the three class strings moved
into `lib/workshop/rails.ts` as literals rather than being assembled from
fragments, and why the generated-utility question above had to be answered by
measurement.

**Browser walk — what was actually looked at.** `next dev` on 3001 with the API
on 8000, `/health` → `{"status":"ok","fuseki":true,"postgres":"ok"}`. Engagement
`eng-a774560a` (Zeta), presenter at `/engagements/eng-a774560a/workshop`,
session started on its one sub-process (140 steps). Rail widths and stage width
read off `getBoundingClientRect()`, visibility off `getComputedStyle`:

```
            nothing pinned          Agenda          Ask        Parking lot
 900px   stage 900  (no rails)   stage 676/224   stage 580/320   (not tried)
1024px   stage 800  224/ 0 / 0   (not tried)     stage 704/320   (not tried)
1280px   stage 736  224/320/ 0   stage 1056/224  stage 960/320   stage 960/320
1440px   stage 896  224/320/ 0   stage 1216/224  stage 1120/320  stage 1120/320
1536px   stage 992  224/320/ 0   (not tried)     (not tried)     stage 672, all
                                                                 three 224/320/320
```

- **At 1024px and 900px the Ask rail had no entry point at all before this
  slice**, and at 900px neither did the agenda rail. Both now open from the
  header at those widths.
- **At 1536px (`2xl`) the defaults stand** — pinning the parking lot puts all
  three rails on screen beside a 672px stage, which is the design, not a leak.
- `document.documentElement.scrollWidth > clientWidth` is **false** at every
  width tried; the header itself does not overflow at 900px even with three
  toggles added.
- **On "roughly 400px of stage":** the review computed that from Tailwind
  classes and the plan says not to restate it as measured. Measured, the 1280px
  default leaves the stage **736px**. The 864px-of-rails case the review had in
  mind was reachable before S13 by pinning the parking lot at 1280px, which
  would have left **416px**; after S13 that combination cannot occur below 2xl.
- **Keyboard.** Header tab stops, in order: `Change plan`, `Agenda`,
  `Ask (140)`, `Parking lot`, `Exit`. With the Ask toggle focused, **Space**
  flipped `aria-pressed` `false` → `true` and the rail measured 320px **while
  the slide counter did not move** (`Workshop · Welcome` before and after) —
  PB-063's fix still holds with three new buttons in the presenter. **Enter** on
  the same control closed it again. From `body`, `ArrowRight` advanced
  `Workshop · Welcome` → `Workshop · Stream overview · O2C` and `ArrowLeft`
  returned it, so the window listener is untouched. `aria-pressed` tracked the
  pinned rail on all three controls, subject to the QUALIFIED note above.
- **Console:** no errors on the presenter route.
- **Nothing was disturbed, so nothing needed restoring.** `eng-a774560a`'s last
  audit event is `2026-12-06T19:37:59` (`process.xml_saved`), before the dev
  server for this walk was started; the walk added none. The
  `20:30:18`–`20:30:51` burst in `audit_events` is the **API test suite's** own
  throwaway engagements, the same shape as its earlier runs at `19:28`, `19:32`
  and `20:01`. Session plan, started flag and pinned rail are React state and
  are not persisted.

**Playwright: not run, and no e2e run is claimed.** `ots-keycloak-1` is stopped
and `sso-required` fails closed without Keycloak on 8081
(`apps/web/playwright.config.ts:11-13`). **S13 moves no selector**, checked
rather than copied: the only spec that reaches the presenter is
`e2e/lib/demo-recording-flow.ts`, which asserts the URL at `:168` and the text
`"Stakeholder workshop"` at `:174` — that string is rendered by
`components/workshop/workshop-slides.tsx:45`, which this slice does not touch —
and it touches no rail.

**Backlog.** PB-063 already archived; verified, untouched. **PB-093 stays
Open** at `docs/PRODUCT_BACKLOG.md:124` — projector-safe theme, large type,
labelled controls. F16 is the reachability defect and closing it does not close
PB-093; the commit body says so.

## Pass 11 — findings: 3

S14. F11 and F12. The e2e half, run for the first time on this machine: PB-118
moved the auth-required API off the port another project's container holds, so
`npx playwright test --project=chromium` starts instead of dying on a 120s
webServer timeout.

**The plan's premise was wrong, and the run said so in 45 seconds.** Before any
repair: **8 failed, 2 skipped, 0 passed**, and *seven of the eight failed in the
same place* — `createEngagementViaUi`, waiting for
`button "Create and open streams"`. The dialog's confirm button is
**"Create and open Step 1"** (`components/engagements/create-engagement-dialog.tsx:202`).
Not one spec reached a single selector in § S14's evidence table. The plan and
both handoffs call that helper clean — "do not rewrite what four specs depend
on" — and the file:line wins: it was the one break behind the whole suite.
The other eleven rows of that table were real, and unreachable behind it.

**Nine stale strings this plan's table does not list**, each read off the source
and each proved by a run:

| Asserted | Actually rendered |
|---|---|
| `button "Create and open streams"` | `"Create and open Step 1"` (`create-engagement-dialog.tsx:202`) |
| `getByText("Loaded")` after a load | `"Native template"` / `"Copied template"` (`vertical-process-matrix.tsx:326-327`) |
| `button "Save row"` → `"Teleology row saved."` | `"Save outcomes"` (`teleology-row-editor.tsx:187`) → **`"Target outcomes saved."`** (`teleology-workspace.tsx:187`) |
| `placeholder "Add goal…"` | `button "Add objective"` + `placeholder "What outcome are we targeting?"` (`objectives-editor.tsx`) |
| `heading "Reality ↔ Objectives"` | **neither a link nor a heading** — the only render of that string is the loading line `"Loading Reality ↔ Objectives…"` (`reality-workspace.tsx:217`). The heading is `"Reality ↔ Target"` (`reality/page.tsx:46`) |
| `heading /Process · Order to Cash/` | `"Current Flow · Order to Cash"` (`streams/[streamId]/process/page.tsx:78`) |
| `link "Ontology"`, `link "Continue to teleology"`, `link "Alignment"`, `link "Overview"` | none exist. The wizard's own footer carries the journey: `"Continue to Current Flow"`, `"Continue to Data Model"`, `"Continue to Target State"`, `"Continue to Gap Analysis"`, `"Continue to Initiatives"`, `"Continue to Review"` (`lib/constants/navigation.ts:36-102`) |
| `link "Gap Analysis", exact` | a complete stepper chip is named `"<ShortLabel>, complete for every loaded stream in scope"` (`lib/scope/step-complete-label.ts:17`) and an incomplete one carries its number, so an exact match on the bare word can never hit either |
| `button /Develop Sales Proposal/` on the BPMN tab | **a step is not a button.** bpmn-js renders the diagram as one SVG that the accessibility tree exposes as a single `img` carrying every label as text; the inspector says it outright — "Select a process step on the canvas to assign a function unit." Clicked by `.djs-element[data-element-id="Task_etom_EARoot_EA5_EA1_EA2_EA7571"]`, the telecom baseline's own id |

**Four specs held a private copy of engagement creation** (`no-copy-paste`):
`seed-promote`, `process-actor-method`, `ask-show-and-tell` and
`reality-scoped-edit` each inlined the eight lines `createEngagementViaUi`
already provides, differing only in name, client and industry — which is why one
wrong button name broke four specs at once. All four now call the helper.

**Two siblings the plan does not name**, found by `grep -rn "Load baseline\|Reality ↔ Objectives\|Add goal…\|Save row" apps/web/e2e/`:
`ask-show-and-tell` and `seed-promote` clicked the same non-existent
`"Load baseline"`, and `reality-scoped-edit` carried the whole stale step-4
trio. Repairing only `demo-recording-flow.ts`, as step 2 says, would have left
three specs clicking a button that exists nowhere — the same fixture-truth error
in another file. This is the sixth slice running to fix a sibling its plan
section does not list.

**`loadO2cAndP2pBaselines` was renamed `confirmO2cAndP2pScope`.** Nothing is
loaded by hand any more: `scope-directory-workspace.tsx:288` auto-loads the
native templates with the vertical, which engagement creation sets, and
`baseline_loaded` is flipped by the step-1 save
(`engagements_router.py:625-632`, `autoLoadTemplates` always true in
`buildStep1ConfigPayload`). A name that says "load" when it confirms is the
defect this slice is about, aimed at the helper itself.

### The three findings, all in my own repair

- **finding: the first draft waited for a control the screen has no reason to
  show.** `confirmO2cAndP2pScope` required `button "Save Step 1"`, which renders
  only when the form is dirty (`scope-directory-workspace.tsx:437`). With the
  natives already loaded there is nothing to save, and the run timed out on it.
  It now saves when there is something to save, and the footer's label is
  matched as a substring so it matches both `"Continue to Current Flow"` and
  `"Save & Continue to Current Flow"`.
- **finding: the repair typed an objective into the wrong stream's row.** The
  Target State editor opens on whichever row it defaults to; a run put
  "Ship orders same day" on **c2m** while the Reality page reads o2c — verified
  in the database, `teleology_rows` for that engagement showed the goal on c2m
  and empty o2c. Silent, and exactly the class of mismatch this suite exists to
  catch. Both call sites now click the `O2C` chip first
  (`components/streams/stream-chip-bar.tsx:51-58`).
- **finding: two assertions were written against labels the controls do not
  render.** `#function-unit` shows the unit's **id** (`sales`), not the label
  (`Sales`) its option was picked by, and the thesaurus trigger is a bare
  `<SelectValue />` (`thesaurus-panel.tsx:183-185`) showing `apqc`, not
  `APQC PCF`. Both are matched case-insensitively now, each with a comment
  saying why — and both are declared below as product nits rather than hidden
  behind the matcher.

### Every `page.goto` accounted for (step 3)

`grep -rn "\.goto(" apps/web/e2e` → 12. Seven are `page.goto("/engagements")`,
the list root, which the plan itself calls a legitimate entry point. The rest:

- `demo-recording-flow.ts:378,383,388` — the three notebooks of
  `runParallelConsultantDiscovery`. **Direct URL is the point**, now said in a
  comment: the spec exists to prove three tabs can be worked in parallel, which
  is a direct-URL entry by definition. Everything downstream of them is clicked.
- `demo-recording-flow.ts`'s old `goto` into `/reality` — now a click, through
  the Continue chain and `"Compare against the loaded baseline"`.
- `ask-show-and-tell.spec.ts` and `reality-scoped-edit.spec.ts` (two gotos) —
  all now clicks.
- `seed-promote.spec.ts`'s goto into `/streams/o2c/ontology` — now two Continue
  clicks.
- `sso-required.spec.ts:177` — **left exactly as it was**, with a comment saying
  why: it runs only in the `sso-required` project, which needs Keycloak on
  :8081, held here by an unrelated process (PB-121). Changing the navigation of
  a spec that cannot be run is what step 1 exists to prevent.

## Pass 12 — findings: 0

The suite re-run, selector by selector, with every repair seen to fail first.

**Passing, from 0 before:** `consultant-parallel-discovery` (25.5s),
`ask-show-and-tell` (19.3s), `process-actor-method` (9.9s). The first of those is
the whole parallel journey including the click-walk to Reality.

**Four remaining failures, each named with a cause that is not a selector:**

1. `consultant-flow` and `demo-script` — the LLM. The page says it plainly:
   *"Gap bridging failed: Gap-bridge agent unavailable: 400 Your credit balance
   is too low to access the Anthropic API."* The app is behaving correctly —
   it reports the failure instead of faking a result. To learn whether anything
   past that wall is still stale, those two assertions were **temporarily**
   removed in a probe, the suite run, and the file restored byte-identical by
   hash; the probe reached the Review page, so nothing between is stale. The
   probe's own `toHaveCount(4)` mismatch (it saw 2) proves nothing, because the
   probe skipped the work that marks those steps complete — so that assertion is
   **left untouched**.
2. `reality-scoped-edit` — the membership gate, working as designed. Its API
   section expects `200` from a stakeholder PATCH and gets **404**. Verified in
   the database: that engagement's `participants` holds exactly one entry,
   `user-consultant`, and `user-stakeholder-1` is not a participant.
   `membership.py:3-6,56-61` returns 404 for a non-participant on purpose —
   "404 so a guessed id is not confirmed". The spec predates engagement
   membership (PB-047 / PB-048); making it pass means adding a participant
   through the product, which is those rows' work, not this slice's. The
   assertion is left failing rather than weakened.
3. `seed-promote` — a real product defect, filed as **PB-122** (and **corrected
   in Pass 13**, which found the cause: it is not about Cross-industry at all).
   The step-3 screen renders the app's own
   error boundary: "This screen failed to render · The error is in the app, not
   the service". Not a missing fixture — `data/baselines/generic/` holds the same
   ten files as `telecom/`. The client-side cause is not established and is not
   guessed at. This is the first defect the suite has been able to find here.
4. `p0-scope-gates` — pre-existing and untouched by S14: `:57` expects 403 from
   `POST /api/v1/teleology/{id}/rows/{rowId}/status` and gets 404. The route
   exists (`teleology_router.py:371`) and `_get_row_or_404` runs before
   `require_edit_unit` (`:381-382`), so it is a lookup miss, not a scope denial.
   Also most likely the membership gate of (2).

`sso-login`'s two tests are **skipped**, not failed: `test.skip(!keycloakAvailable)`.

**No unit test was added, and no mutation was run.** This slice changes only
`apps/web/e2e/**`, which no gate runs (`docs/review-levers.md` § Repo gates, E2E
row, which S14 step 5 made say so). Its red-then-green evidence is the run
itself, per selector: eight failures on one wrong button name, then each repair
watched to fail and pass — `Save Step 1`, the BPMN canvas, `sales` vs `Sales`,
the overview's missing stepper, the c2m row, the thesaurus id, the process
heading. Claiming mutations here would be claiming a gate that does not exist.

**Product nits declared, not filed** (none owned by this slice): `#function-unit`
and the thesaurus trigger both render an id where the option was picked by a
label — the same family as PB-109 and the step-6 review's finding. The step-1
matrix cannot be saved when nothing is dirty, so a fresh engagement's
`baseline_loaded` depends entirely on creation having set it.

**Engagement state:** 513 engagements and 1801 audit rows before, 534 and 1854
after — 21 engagements and 53 audit rows from these runs, left by the specs that
failed before their own cleanup. Nothing pre-existing was deleted, and
`eng-a774560a` and `eng-f27e122e`, which the handoff relies on, were re-read
after the runs and are intact.

## Pass 13 — findings: 0

A correction to Pass 12, made the same day by chasing PB-122 in the running app
rather than leaving it at the symptom.

- **PB-122 is not about Cross-industry engagements, and the row said it was.**
  Pass 12 recorded what the Playwright snapshot showed — the error boundary on
  step 3 of an APQC engagement — and called the client-side cause unestablished.
  Opening that exact route (`eng-cd10b4c9`, industry `generic`) in a browser
  renders it **perfectly**: heading, graph, chip bar, footer. The screen dies
  only when the header's **Enterprise functions directory** is clicked, and the
  console names it: `Base UI: MenuGroupContext is missing. Menu group parts must
  be used within <Menu.Group> or <Menu.RadioGroup>`, thrown by `<MenuGroupLabel>`
  and caught by `<ErrorBoundaryHandler>`.
  `components/shell/function-directory-popover.tsx:53-56` renders
  `DropdownMenuLabel` — Base UI's `MenuPrimitive.GroupLabel`
  (`components/ui/dropdown-menu.tsx:56-71`) — as a direct child of
  `DropdownMenuContent`, with no `DropdownMenuGroup` (`:52-54`) around it.
  Reproduced on a telecom engagement too, so it is engagement-independent and
  page-independent; the whole screen goes, header and wizard included.
- **Why only `seed-promote` met it**, and a stale selector this slice missed:
  that spec's "Select first class in the tree" step is
  `page.locator("button").filter({ hasText: /.+/ }).first()`, and the first
  text-bearing button on the data-model page is the header's Functions
  directory, not a tree concept — measured in the live DOM, which lists
  `Functions10`, `consultant`, `Validate data model`, `Technical details (data
  service)` and only then the first concept. The selector has been wrong since
  the header gained that control; it reads as "the first button" and means "a
  header control". It is in this design's scope and is **not** fixed here,
  because the spec cannot pass until the component does, and the component is
  not this slice's to change — see the note below.
- The component fix is one wrapper and belongs to **PB-122** with its own design
  record: `function-directory-popover.tsx` is inside this design's globs, but
  this design's Problem is the workshop journey and its e2e suite, not a Base UI
  misuse in the shell. Four earlier moments in this plan were answered the same
  way — a separate record, not a wider reading of an existing one.
- Nothing in this pass changes code. Pass 12's other three named failures stand
  as recorded.

## Pass 14 — findings: 3

S15. F9. The BPMN save: one write per settled edit, an in-flight guard, and a
precondition that refuses a stale overwrite. All three findings are defects in
**this slice's own code**, found before it shipped — two by reading it, one by
driving it in a browser — and all three are fixed in this commit.

**The plan's § S15 did not know two things, and both held up.**
`apps/web/e2e/consultant-parallel-discovery.spec.ts` is a live passing test
again (20.7s in the serial before-state run below), so "two consultants on one
stream" is reachable rather than argued. And step 4 is measurable: `audit_events`
attributes by `engagement_id`, which is how the before/after below was counted.

**What the editor actually did, measured rather than inferred.** The plan says
each command tears down and re-imports the modeler. It does, and the consequence
is sharper than "the viewport jumps": on `eng-4fc9d2e4`, selecting a task and
pressing ArrowRight six times produced **one** command and **one** write, because
the first command destroyed the canvas and with it the selection, so presses two
to six went nowhere. The inspector read "Select a process step on the canvas to
assign a function unit." while the consultant was still looking at the step they
had selected. The 1:1 row count was not restraint; it was the screen refusing a
second edit.

### Finding 1 — the in-flight guard would have wedged the queue for ever

The first wiring had `writeXml` `await runGapAnalysis()` **inside** the window
the guard holds open. `aiGapService.analyzeDebounced`
(`lib/services/process-service.ts:175-199`) clears a superseded timer and
**never settles the promise it already returned**. So one concurrent tag edit —
`handleAssignFunction` (`:465`) calls `runGapAnalysis` too — would have left that
await pending for ever, `inFlight` true for ever, and every later BPMN command
queued behind it and silently never written. Before this slice a hung promise
cost one call; with a guard it costs the session.

Fixed by kicking the analysis off unawaited after the write and the progress
notification, so the guard covers the **write** only, which is what
`no-double-submit` is about. The never-settling promise itself is **pre-existing
and left alone**: settling it would have to invent an answer for the superseded
caller, and `lib/services/process-service.ts` is in scope but is not what F9
names. Declared below.

### Finding 2 — the conflict banner outlived the conflict

Walked in a real browser (below). After a 409, clicking **Reload the diagram**
reloaded correctly — and left the error banner on screen still reading
"Reload before saving", telling the consultant to do what they had just done.
`ambiguous-signals`, in the family of the ontology banner collision the handoff
carries unowned. Fixed: the action clears `banner` and `saveMessage` before
calling `load()`. Pinned by an assertion, and the mutation that removes the two
lines fires.

### Finding 3 — a mutation that reported FIRED against a broken test file

Trap 11, met head on. An assertion added late carried a regex literal written
with **real newlines inside it**, so the test file no longer parsed. The next
mutation run reported `FIRED` for a change to `process-workspace.tsx` that
nothing in the suite asserts — the file was red before the mutation touched
anything. A mutation harness that only reads the exit code cannot tell "the
assertion caught it" from "the suite was already broken". Fixed by rewriting the
assertion as `[\s\S]*?` spans, confirming 12/12 green first, and re-running all
five of that batch's mutations against a green baseline. The false FIRED is
**not counted** in the 56 below.

### Evidence

**Red first, both suites, both readings shown.**

- `lib/process/xml-save-coalesce.test.ts` against no helper:
  `Error: Cannot find module './xml-save-coalesce'` — 0 pass, 1 fail.
  With the helper and before the components changed: **9 pass, 3 fail** — tests
  10, 11 and 12 are the source-text pins for the editor, the workspace and the
  409, and they describe code that did not exist yet. Green after: **12 pass**.
- `services/api/tests/test_process_xml_precondition.py` against `process_router.py`
  reverted to `65ef233` (copied to the scratchpad first, restored by hash
  `3dbd353c…`, trap 5): **5 failed, 1 passed**, the failure being
  `KeyError: 'updatedAt'`. The one that passed is
  `test_no_precondition_still_saves`, and that is the point — the compatibility
  window must be green on **both** sides of this change or it is not a window.
  Green after: **6 passed**.

**Mutations: 56, every one confirmed to have changed the file before it ran and
restored by hash after; 56 fired, 0 survived.** 28 on the coalescer test, 23 on
the precondition test, 5 on the late additions. Four are worth naming because
they are the ones that could have been vacuous: M09 (`concurrentPeak` 1 → 2 —
the no-double-submit pin), M46 (`!=` → `==` on the two statuses, the plan's own
`test_the_precondition_can_fail`), M51 (`==` → `!=` on the audit count after a
refusal), M55 (`void runGapAnalysis()` → `await` in the source, Finding 1's own
guard).

**Step 4 — audit-row volume per edit session, measured on `eng-4fc9d2e4`
(a throwaway "Globex Telecom" engagement the suite created, O2C loaded).** One
fixed gesture sequence: six times over, click the task `Task_etom_EARoot_EA5_EA1_EA2_EA7571`
and press ArrowRight — six real bpmn-js commands inside about a second. Rows
counted with
`select count(*) from audit_events where action='process.xml_saved' and engagement_id=…`:

| | before (`65ef233`) | after |
|---|---|---|
| commands issued | 6 | 6 |
| `process.xml_saved` rows | **6** (3 → 9) | **1** (9 → 10) |
| writes per command | 1 | 0.17 |

The re-click is needed in the before state and not in the after state, and that
is the honest shape of the comparison: before, the selection is destroyed by each
write, so six commands cost six clicks and six rows; after, the selection
survives and the same six commands cost one row. **A caveat worth stating: the
volume falls per command, not per session in every case.** A consultant making
six edits spaced minutes apart still writes six rows, correctly — the 750 ms
window coalesces bursts, not deliberation. The plan's "one audit row per command"
is right about the ratio and the fix removes it; it is not a claim that every
session's total falls.

**Manual check (the half the plan says a test cannot reach), `eng-4fc9d2e4`,
O2C, BPMN tab, 1280x900.** Task selected, ArrowRight pressed: the task moves, the
**selection outline stays on it**, the inspector still reads "SELECTED STEP ·
Develop Sales Proposal" with its function unit and systems, and the **viewport
does not jump**. Before the change the same gesture emptied the inspector. The
appended task, the five lanes and the scroll position are where they were.

**The 409, driven end to end rather than asserted.** A second consultant's write
was issued against the same stream from outside the browser (a plain PUT with no
precondition, which is the compatibility window in use). The next nudge in the
browser sent the stamp the page still held and the server refused it. On screen:
`data-variant="error"`, `role="alert"`, `aria-live="assertive"`, reading
*"This process map changed since you opened it (stored
2026-12-10T05:49:04.617058+00:00, expected 2026-12-10T05:47:48.811149+00:00).
Reload before saving."* with a **"Reload the diagram"** button. The consultant's
own edit stayed on the canvas and stayed selected — a 409 is the one failure
where the local diagram is the newer one, so restoring the acknowledged XML over
it would discard work they can see. Reload re-imported through the handle (the
two tasks the other consultant added appeared, "20 untagged of 21" → "22 untagged
of 23") without a remount, and after Finding 2's fix the banner is gone
afterwards. Console on that route: the only errors are Chrome's own notices for
the two 409 responses.

**`when-the-fallback-fails`, answered in code and not only in prose.** The
coalescer reports `{ kind: "restore", xml }` only when nothing newer is queued;
with a newer command queued it reports `{ kind: "keep", reason:
"newer-command-queued" }` and the queued write runs next, and when the very first
write fails with nothing acknowledged it reports `{ kind: "keep", reason:
"no-acknowledged-xml" }`. Two tests pin the two `keep` reasons separately, and
mutating either into the other fires.

**`early-exit-keeps-the-record`.** `save_xml` assigned the XML and then called
`record_audit` with nothing between them, so a rejection added anywhere after the
assignment would have audited a save that never happened. The 409 is raised
**before** the assignment, and `test_a_refused_write_records_no_audit_row` holds
it there: one accepted save is exactly one row, and the refusal that follows adds
none.

**Scope, checked with the gate's own matcher and not fnmatch (trap 6).**
`pg._any(path, pg.design_scope(text))` returns IN for all eight paths this slice
touches. `apps/web/components/shared/status-banner.tsx` returns **OUT** and is
**not touched**: the conflict banner needed an action control and `StatusBanner`
already had `actionLabel` / `onAction` (`:20-22, :104-114`), so the reload is a
prop, not a component change. `apps/web/playwright.config.ts` is OUT as well and
is not touched. That is the sixth time in this plan the answer was to stay inside
the globs.

### Declared, not fixed

- **The two 5-minute e2e failures are not the LLM, and the handoff says they
  are.** On this tree, at `65ef233`, `consultant-flow` and `demo-script` both
  time out at `e2e/lib/demo-recording-flow.ts:324` waiting to click
  **"Bridge gaps with AI"**, which renders `disabled` with
  `title="Add a goal before bridging gaps."` —
  `components/alignment/alignment-workspace.tsx:253-262` gates it on
  `stream?.units.some((unit) => unit.goals.length > 0)`. The flow never reaches
  the credit wall the handoff and Pass 12 quote; it stops one screen earlier, on
  an engagement whose units carry no goal. Whether the earlier Target State step
  fails to store one, or stores it against a different unit, is **not
  established here** and is not F9's. Both specs fail identically before and
  after this slice.
- **The full chromium project is contention-bound, and a "4 passed" reading
  depends on how it is run.** With Playwright's default 4 workers against one
  `next dev`, seven of ten tests fail on `createEngagementViaUi`'s
  `toHaveURL` (`demo-recording-flow.ts:57`) after its 15s expect timeout — the
  engagement **is** created (it appears at the top of a 485-row list in the
  failure snapshot) and the client-side navigation to
  `/engagements/[id]/streams` does not finish in time. The same spec run alone
  passes in 19.2s. Measured three ways on this tree: cold 4-worker **0 passed /
  8 failed**, warm 4-worker **1 passed / 7 failed**, serial **4 passed /
  4 failed**. The serial reading is the one this record quotes, before and after.
  Nothing here changes it; the dev database holding ~490 engagements is the
  obvious suspect and is nobody's row yet.
- **`analyzeDebounced` never settles a superseded promise**
  (`lib/services/process-service.ts:175-199`). Pre-existing, in scope, and
  deliberately not fixed here — see Finding 1. S15 removes its reach rather than
  its cause.
- **An import echoes one write.** `modeler.importXML` clears the command stack,
  which fires `commandStack.changed`, so a reload or a rollback produces one
  further save of the XML just imported. Pre-existing — the old code re-imported
  on every change and did the same — and bounded: the echoed write carries the
  stamp the server just issued, so it matches, and the state it stores is the
  state already there. Not widened into this slice.

## Pass 15 — findings: 0

Pass 14's three findings re-checked in the code, and every gate read rather than
predicted.

- **Finding 1, the wedge.** `writeXml` now ends `void runGapAnalysis();` and the
  guard closes when the PUT settles. Two assertions hold it — one that the call
  inside `writeXml` is unawaited, one that `await runGapAnalysis(` does not occur
  inside that callback — and `handleAssignFunction`'s own `await runGapAnalysis()`
  (`:465`) is deliberately untouched, so a doesNotMatch over the whole file would
  have been wrong and is scoped to `writeXml`'s body instead.
- **Finding 2, the banner.** Re-walked: a second competing write, a nudge, the
  409 banner, **Reload the diagram** — and the banner is gone afterwards
  (`document.querySelector('[data-slot="status-banner"]')` returns null). The
  reload itself still works: "20 untagged of 21" → "22 untagged of 23".
- **Finding 3, the false FIRED.** All five mutations of that batch re-run against
  a suite confirmed 12/12 green first; all five fired.

**One thing this pass found and could not fix inside the globs, so it is filed
rather than folded in.** Making `updated_at` a required field turned the API
suite red at `services/api/agents_router.py:1365` —
`ValidationError: updatedAt Field required`. `agents_router.py:1364` holds
`_process_state_model`, a private copy of `process_router.py:95`'s `_to_model`
with the same four fields and no stamp. `services/api/agents_router.py` is
**outside** this design's seventeen globs (`pg._any` → False), and widening a
glob to reach it is the move this plan has refused five times. So the field ships
as `str | None`, every response from `process_router` carries a stamp because
`_to_model` reads it off a NOT NULL column (`db_models.py:96`), and the duplicate
is **PB-123** with the consequence stated on its row: `apply-bpmn-edit` returns
`updatedAt: null`, which is harmless only because the workspace reloads through
`processService.load` immediately afterwards.

**A second pre-existing test had to be re-pointed, not weakened.**
`apps/web/lib/nested-honesty.test.ts:109` pinned `handleXmlChange` by its
implementation: `previousXml`, `catch`, `setSaveMessage(null)`,
`bpmnXml: previousXml`. S15 moves all four out of that function. The test now
asserts the same three guarantees where they live — the message cleared before a
write (`writeXml`), the failure caught and reported (`reportXmlSaveFailure`), and
the rollback going to a previous XML rather than the last keystroke (the
coalescer's `acknowledged`, which is the last XML the **server** took and is
strictly stronger than the local value the test used to name). Eight mutations on
the re-pointed assertions, all fired.

**Gates, every number read off the tool.**

```
ci-web.yml's three steps, extracted from the workflow, with BOTH
.next/dev/types and .next-sso-required cleared first:
  Unit (npm test)                 222 pass, 0 fail   exit 0   (210 at 65ef233)
  Type errors do not increase     38  / baseline 38  exit 0
  Lint errors do not increase     14  / baseline 543 exit 0
API suite (Postgres 5434 + Fuseki 3030)            438 passed (432 at 65ef233)
ruff==0.15.20   check .          → All checks passed!
                format --check . → 171 files already formatted
                (process_router.py was formatted BY NAME after the first
                 --check named it; the diff is comment wrapping only)
bash .githooks/process-gate kg check  ✅ 435 / 179 / 115  (432 / 178 / 113 before)
npx playwright test --project=chromium --workers=1
  before (tree at 65ef233)  4 passed, 4 failed, 2 skipped  (11.5m)
  after                     4 passed, 4 failed, 2 skipped  (11.6m)
  Passing both times: ask-show-and-tell, consultant-parallel-discovery,
  process-actor-method, seed-promote. The four failures are byte-identical in
  cause before and after — two on the disabled "Bridge gaps with AI", one 403
  expected / 404 received (p0-scope-gates:57), one 200 expected / 404 received
  (reality-scoped-edit, the membership gate). S15 moves no selector and the run
  says so.
next build  NOT RUN and not claimed — it still cannot run on this tree
  (PB-113's own 38 errors). ci-web.yml runs no build.
```

**One interruption worth recording rather than hiding.** The first API-suite run
after the field was made optional failed `test_step3_data_model.py::test_step3_custom_process_initializes_blank_ontology`
with `httpx.ConnectError`. `docker compose ps` showed `ots-fuseki-1` had stopped
during the session; `docker compose up -d fuseki` brought it back and the suite
read 438 passed. Nothing in this slice touches Fuseki.

## Sign-off

Covers **S4, S5, S6, S7, S8, S9, S10, S11, S12, S13, S14 and S15**,
cumulatively — every slice this design is the record for. S16 belongs to a
different design; this block is rewritten as each lands.

```
Group 1 · DRY & shared code           [x] checked — S7 copies alignment/page.tsx's prop expressions rather than inventing a shape; S6's and S12's tests went into the existing nav-truth.test.ts, S7's into lib/shell/, S8's into lib/alignment/, S9's and S11's into lib/process/, S10's into a new lib/initiatives/. S11 imports the BPMN namespace from bpmn_utils rather than restating it. S14 DELETES four private copies of engagement creation from four specs, which is why one wrong button name broke all four, and renames loadO2cAndP2pBaselines to confirmO2cAndP2pScope because nothing is loaded by hand any more. S12 LIFTS a rule out of a component into lib/constants/navigation.ts so the stepper holds no copy of it. S15 does the same for the BPMN save: the trailing window, the in-flight guard and the restore rule are a pure helper in lib/process/xml-save-coalesce.ts and the workspace holds none of them, and it DECLINES to write a second _to_model beside process_router.py's — agents_router.py already has one, which is PB-123, not a glob to widen. S13 does the same for the rails — railVisibilityClass and nextOpenRail live in lib/workshop/rails.ts and the component holds no breakpoint — and DECLINES the plan's key-handler.test.ts, which would have been a second predicate beside lib/workshop/key-intent.ts
Group 2 · Quality / safety            [x] checked — ci-web's ratchets have not moved across ten UI slices (45/45, then 38/38 once PB-117 cleared seven TS7053; 543/543 throughout). S9, S10 and S11 are the safety slices; S12 removes a jump into a step the engagement is not ready for; S13 adds no write path and no new dependency, and leaves the no-rail-pinned behaviour byte-identical to before. S15 is the write-path slice: it REMOVES a silent overwrite (409 on a stale precondition), removes a save per command, and adds an in-flight guard where there was none — and its own first wiring would have wedged that guard for ever on a promise that never settles, found and fixed before it shipped (Pass 14, Finding 1)
Group 3 · Architecture / hygiene      [x] checked — thirteen out-of-scope or out-of-plan items surfaced and declared rather than folded in silently: PB-116, PB-117, the breadcrumb defect (Pass 3), S8's step 5 (Pass 5), PB-111's recovery gap (Pass 6), the shared DraftActionCard gate, the F7 residue in initiative_draft.py, DialogFooter's mobile button order (Pass 7), the private-name import from bpmn_utils, the unblocked "Replace steps from diagram" (Pass 8), the wizard footer left ungated on purpose and three lower-case "sign-off" strings left standing (Pass 9), and from S13 — next build cannot run on this tree at all, failing on one of PB-113's own 38 errors in a file no slice here touches; and from S14 — PB-122 (step 3 fails to render for a Cross-industry engagement, the first defect this suite has been able to find here), two id-for-label nits on the function-unit and thesaurus triggers, reality-scoped-edit's API section left failing on the membership gate that PB-047/PB-048 own, and sso-required.spec.ts:177 left untouched because its project cannot be run; and from S15 — PB-123 (a second, stampless construction site for ProcessStateModel in a file outside these globs), analyzeDebounced never settling a superseded promise, the one write an import echoes, the two 5-minute e2e failures being a disabled "Bridge gaps with AI" rather than the LLM credit the handoff names, and the whole chromium project being contention-bound at 4 workers
Group 4 · Process                     [x] checked — ten slices, ten commits, both trailers each; every departure recorded in the pass that made it, including S8's undone step, S9's two unnamed siblings, S10's refused step 4, S11's deliberate non-blocking of seed_from_process, S12's two resolutions of contradictions inside its own plan section, and S13's four: a struck step verified rather than redone, a Tests bullet declared moot, a >= 10 floor moved to >= 4, and three stale plan anchors corrected against the files. S14's departure is the largest: its plan section's premise was wrong — seven of eight specs failed on createEngagementViaUi, the one helper the plan calls clean, before reaching any selector in its table — so the slice repaired that helper, nine strings the table does not list, and three sibling specs step 2 says to leave alone. S15 records four of its own: the gap analysis deliberately left OUTSIDE the in-flight window against the plan's "await" reading of step 1, the audit-volume claim qualified rather than repeated (the ratio falls, not every session's total), updated_at shipped as optional for a reason that is a filed defect and not a preference, and a pre-existing assertion re-pointed rather than deleted
Group 5 · Intuitive UI                [x] checked — S6 walked at two viewports; S7's before/after read off the running app (11 → 10); S8's renamed strings read off Gap Analysis and Reality; S9's three dialogs opened, cancelled and twice confirmed; S10's three card states put on one screen and every control clicked; S11's blocked state produced on a real 140-step diagram; S12's gated stepper produced on a real engagement with scope deliberately not ready; S13's presenter driven at five widths — 900, 1024, 1280, 1440, 1536 — with every rail pinned and unpinned and the stage width measured at each; S15 drove the BPMN tab on eng-4fc9d2e4 at 1280x900: a task selected and nudged keeps its selection, its inspector and the viewport, where before the change the same gesture emptied the inspector; a competing write from outside the browser produced the 409 banner with its Reload control, the consultant's own edit still on the canvas, and the banner gone after the reload. S14 walked the whole seven-step journey in a real browser by clicking only what the screens afford, which is how it found that the overview offers no stepper, that a BPMN step is not a button, and that the Target State editor opens on a row the Reality page does not read
Group 6 · Signal integrity            [x] checked — 91 mutations across the ten slices. Ninety fired. One SURVIVED (S11's count threshold) and closing it exposed a control with no disabled prop at all; one further mutation (S12's #8) reported "survived" because the MUTATION was wrong, not the test, and fired once written properly. S13 confirmed all 25 of its own mutations CHANGED the file before running them, for exactly that reason, and none survived. Three slices have had an assertion of the author's own strengthened before shipping: S9, S10, S11. S15 adds 64 mutations, every one confirmed to have CHANGED the file before it ran and restored by hash after; 64 fired, 0 survived. One further mutation reported FIRED falsely because the test file it ran against had been broken by a regex literal written with real newlines — it is recorded in Pass 14 as Finding 3, is NOT counted in the 64, and the batch was re-run against a suite confirmed green first. S14 adds no mutation and says why: it changes only apps/web/e2e/**, which no gate runs, so its red-then-green evidence is the run itself — eight failures on one button name, then each repair watched to fail and pass — and three of its own assertions were found wrong by that run and fixed
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path touched by any of the twelve slices. S15's 409 is a concurrency precondition, not authorisation: it is raised after the existing consultant gate (ConsultantDep) and gate_engagement_access, and refuses a write on the row's age, never on who is asking. "scopeReady" is wizard progress, not authorisation; S13's pinned rail is local React state that is never persisted and never sent

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable     [x] checked (S6, S7, S8, S9, S10, S11, S12, S13) — S6: Present is a
                                          header tab stop with a visible ring, Enter navigated to
                                          /workshop. S7: the corrected count is inside the trigger's
                                          aria-label. S8: the renamed heatmap column is a real <th>.
                                          S9 and S10: Enter opens the dialog, focus lands on Cancel,
                                          Escape closes it and focus returns to the trigger.
                                          S11: disabling a control removes it from the tab order, so the
                                          reason is announced instead — StatusBanner's warning variant is
                                          role="status" aria-live="polite".
                                          S12: read out of the live DOM on a scope-not-ready engagement —
                                          step 1 renders as an <a> and is tabbable; steps 2 through 7 are
                                          <div>s, not tabbable, so the gated steps are skipped rather
                                          than focused-and-dead.
                                          S13 — THIS IS THE KEYBOARD SLICE, so none of these three levers
                                          may read n/a. Driven on eng-a774560a: the three new rail
                                          toggles are header tab stops in source order between "Change
                                          plan" and "Exit"; SPACE on the focused Ask toggle flipped
                                          aria-pressed false -> true and put the 320px rail on screen
                                          WITHOUT moving the slide counter, so b667baa's workshopKeyIntent
                                          still leaves Space to the focused control now that there are
                                          three more of them; Enter closed it again; ArrowRight and
                                          ArrowLeft from body still drive the stage. F17's unlabelled X
                                          now reads "Remove parameter", and all five size="icon" Buttons
                                          under components/ carry a label, asserted by name.
                                          n/a for S4 and S5 — neither renders anything.
                                          QUALIFIED (S13): aria-pressed on the three toggles reports
                                          PINNED, not ON SCREEN. At 1440px with nothing pinned both side
                                          rails are visible while both toggles read "false". Making it
                                          mean "on screen" needs the viewport measured in JS, which this
                                          slice does not add; dropping it would announce no state at all.
                                          QUALIFIED (S13): the icon-button sweep sees only
                                          <Button size="icon". A bare <button> or a size class is
                                          invisible to it — a separate brace-aware grep for icon-only
                                          <button> elements with no aria-label returns 0 today, so the
                                          blind spot is empty, but it is a blind spot.
                                          QUALIFIED (S12): the gated stepper chips carry NO aria-disabled
                                          and no explanation. Pre-existing treatment of steps 2-6.
                                          QUALIFIED (S9, S10): components/ui/dialog.tsx sets no aria-modal.
                                          QUALIFIED (S8): the heatmap's scope rows are <tr> with onClick,
                                          no tabIndex, no role — 0 focusable elements in the table.
                                          PRE-EXISTING, owned by no slice. S13 is the keyboard slice and
                                          did NOT widen to cover it: the heatmap is alignment-workspace,
                                          not the presenter, and F16/F17 name neither.
  works-at-real-viewport-sizes            [x] checked (S6, S8, S9, S10, S11, S12, S13) — 1280x800 and 375x812,
                                          nothing clipped or overlapped on any route touched. S9's dialog
                                          measures 384x201 at 1280 and 343x241 at 375. S10 at 375: Accept
                                          and Dismiss side by side without wrapping. S11 at 375: the
                                          blocked banner wraps to four lines inside its card.
                                          S12 at 375: all seven step chips fit on one row with the gated
                                          six as plain numerals, and
                                          document.documentElement.scrollWidth is NOT greater than
                                          clientWidth — no page-level horizontal overflow.
                                          S13 — THE VIEWPORT SLICE. Presenter measured at 900, 1024, 1280,
                                          1440 and 1536. Stage width with nothing pinned: 900 / 800 / 736
                                          / 896 / 992. With the Ask rail pinned: 580 / 704 / 960 / 1120.
                                          With the agenda rail pinned: 676 / - / 1056 / 1216. Below 1280
                                          the Ask rail previously could not be shown AT ALL; below 1024
                                          neither could the agenda rail. At 1536 the defaults stand and
                                          all three rails co-occupy beside a 672px stage, by design. No
                                          page-level horizontal overflow at any of the five, and the
                                          header does not overflow at 900 with three toggles added.
                                          n/a for S4, S5, S7 — S7 changes no layout.
                                          QUALIFIED (S6, S9): dialog-footer and header controls are 28-32px
                                          tall, under the 44px touch guidance — the design system's size-sm.
                                          S13's three toggles are the same size-sm, so they inherit it.
                                          QUALIFIED (S10): below 640px DialogFooter's flex-col-reverse puts
                                          the destructive button ABOVE Cancel.
  matches-the-existing-component-language [x] checked (S6, S7, S8, S9, S10, S11, S12, S13) — no new primitive in
                                          any of them. S9's and S10's dialogs are copied from
                                          scope/enterprise-functions-directory.tsx:204-242. S10 FOUND AND
                                          FIXED a divergence: its dialog description first used a prose
                                          fallback that read as a different sentence while the dialog
                                          faded. S11 reuses the StatusBanner already imported in the file
                                          and the `disabled` prop every control there already takes.
                                          S12 adds no component and no markup: it changes three strings
                                          and swaps an inline boolean for a call.
                                          S13 copies the parking lot's own toggle, which was already in
                                          this header at :637-646 — size="sm", variant default-when-on
                                          else outline, className="gap-1.5", a lucide icon at size-4, a
                                          word, and a count in parentheses when non-zero. The Ask toggle
                                          takes its count from ask.remaining, which AskPanel already
                                          receives. No new component, no new size, no new spacing.

Tests added:           S4: test_every_called_workflow_exists
                       S5: + test_web_ci_runs_the_unit_gate, test_web_ci_baseline_is_readable,
                           test_no_gate_step_is_tagged_on_a_uses_step
                       S6: apps/web/lib/nav-truth.test.ts — four
                       S7: apps/web/lib/shell/engagement-route-props.test.ts — one
                       S8: apps/web/lib/alignment/score-vocabulary.test.ts — one
                       S9: apps/web/lib/process/destructive-controls.test.ts — two
                       S10: apps/web/lib/initiatives/status-transitions.test.ts — two;
                            services/api/tests/test_initiative_status.py — three
                       S11: services/api/tests/test_bpmn_step_guard.py — six;
                            services/api/tests/test_process_model_steps_editable.py — two;
                            apps/web/lib/process/step-guard.test.ts — three
                       S12: apps/web/lib/nav-truth.test.ts — two more, the plan's own names
                       S13: apps/web/lib/workshop/rails.test.ts — four, the first being the plan's
                            own name "the ask rail has an entry point at every width";
                            apps/web/lib/a11y/icon-button-labels.test.ts — two, the first being
                            the plan's "every icon-only button carries a label".
                            NOT added: the plan's apps/web/lib/workshop/key-handler.test.ts —
                            its step 1 is struck and done, and key-intent.test.ts already is it.
                       S14: none, and the reason is in Pass 12 — the slice changes only
                            apps/web/e2e/**, which no gate runs, so a unit test would assert
                            nothing the suite does not already assert by running.
                       S15: apps/web/lib/process/xml-save-coalesce.test.ts — twelve, the first
                            nine driving the pure coalescer on a clock the test owns (including
                            the plan's own name, "a second command during an in-flight save does
                            not produce two writes") and the last three pinning, as source text,
                            the halves a tsx --test run cannot reach: the editor's effect deps,
                            the workspace's hand-off, and the 409 banner with its Reload control;
                            services/api/tests/test_process_xml_precondition.py — six, the
                            plan's four by name plus test_the_state_carries_the_write_stamp and
                            test_a_refused_write_records_no_audit_row.
                            RE-POINTED, not added: lib/nested-honesty.test.ts:109, which pinned
                            handleXmlChange by an implementation S15 moves. Same guarantees,
                            new addresses.
Mutation-checked:      yes — 91 across S4-S13. S13's 25 are listed in Pass 10 with the assertion
                       each one fired, and all 25 were confirmed to CHANGE the file before being run,
                       because S12 shipped one that did not. A mutation that does not mutate is not
                       evidence.
                       S15: 64 — 28 on the coalescer test, 23 on the precondition test, 5 on
                       assertions added late, 8 on the re-pointed nested-honesty block. All 64
                       fired; none survived; each was confirmed to have changed the file (hash
                       before -> after printed per mutation) and restored by hash after. The
                       four that mattered most: M09 (concurrentPeak 1 -> 2), M46 (!= -> == on the
                       two statuses, the plan's own test_the_precondition_can_fail), M51 (the
                       audit count after a refusal), M55 (void -> await on runGapAnalysis in the
                       source, Finding 1's guard). One reported FIRED falsely, against a test
                       file that was itself broken; Pass 14 Finding 3 records it and it is not
                       in the 64.
                       S14: none. It adds no unit test, and mutating an e2e spec no gate runs would
                       prove only that Playwright reads the file. Its evidence is the run: 8 failed /
                       0 passed before, 3 passing after, with each repair seen to fail first and the
                       four remaining failures named with causes that are not selectors. One
                       temporary probe past the LLM wall was restored byte-identical by hash.
Fixtures re-pinned:    apps/web/ci-baseline.json (S5, new; unmoved by S6–S14 — none lowers a count;
                       PB-120 now owns the fact that its eslint_errors: 543 was measured on a tree
                       holding generated .next-sso-required output, and reads 14 without it).
                       .agent-rfc/fixtures/knowledge_graph.json rebuilt in each slice's own commit; S13
                       ADDS three files, so the file count moves 420 -> 423. S14 adds no source file;
                       431 / 177 / 113 at S14, the rise since 423 / 173 / 104 being PB-118's and
                       PB-119's four new modules, not S14's. S15 ADDS three files (the coalescer,
                       its test, the precondition test), so 432 / 178 / 113 -> 435 / 179 / 115.
                       ci-baseline.json unchanged by S15: tsc 38, eslint 14 against a baseline of
                       543 that PB-120 owns. Nothing here lowers a count, so nothing here may
                       lower a baseline.
Gates run (S13):       ci-web.yml's three steps, as CI will run them, extracted from the workflow:
                         Unit (npm test)                 195 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     543 / baseline 543 exit 0
                       (.next/dev/types cleared first, or tsc reads 42 — trap 11.)
                       API suite (Postgres 5434 + Fuseki 3030 up)           412 passed — S13 changes no
                         Python; run to show it changed nothing
                       ruff==0.15.20:  ruff check . → All checks passed!
                                       ruff format --check . → 166 files already formatted
                       bash .githooks/process-gate kg check                 green, 423 tracked files / 173
                         guardrails / 104 edges (420 / 173 / 103 at S12: three test and rule files
                         added, and one edge with them)
                       the plan's done-when grep, on the file F17 fixed:
                         grep -n 'size="icon"' apps/web/components/process-model/process-model-workspace.tsx
                         → :474 :479 :482 :918 :976, and all five carry aria-label
                       scope, checked with the gate's own matcher and not fnmatch (trap 8):
                         pg._any(path, pg.design_scope(text)) → IN for all five paths S13 touches
Browser walk (S13):    next dev on 3001 + API on 8000, /health ok. eng-a774560a (Zeta), presenter,
                       session started on its one sub-process (140 steps). Five widths, every rail
                       pinned and unpinned, stage and rail widths off getBoundingClientRect and
                       visibility off getComputedStyle; the table is in Pass 10. Space and Enter on the
                       focused Ask toggle, arrows from body, header tab order read out of the live DOM.
                       Console: no errors on the presenter route.
                       NOTHING DISTURBED: eng-a774560a's last audit event is 2026-12-06T19:37:59, before
                       this walk's dev server started; the walk wrote none. The 20:30 burst in
                       audit_events is the API test suite's own throwaway engagements.
Not run:               Playwright — ots-keycloak-1 is stopped and sso-required fails closed without
                       Keycloak on 8081. NO e2e run is claimed for any of the ten slices. S13 moves no
                       selector: the only spec reaching the presenter is e2e/lib/demo-recording-flow.ts,
                       which asserts the URL (:168) and "Stakeholder workshop" (:174) — rendered by
                       workshop-slides.tsx:45, untouched — and touches no rail.
                       next build — CANNOT run on this tree. It type-checks, and fails at
                       app/engagements/[id]/connectors/page.tsx:37 on one of PB-113's own 38 errors, in
                       a file no slice here touches. ci-web.yml runs npm ci, npm test and the two
                       ratchets and no build, so nothing regressed. The question it was run to answer —
                       does Tailwind emit the new 2xl:block literal, which appears nowhere else in the
                       repo — was answered on the running app instead: at 1536px the agenda aside
                       carrying "hidden 2xl:block" measured 224px, display block.
Not done, declared:    S15 — services/api/agents_router.py's duplicate _process_state_model, which is
                       why updated_at ships as optional. Outside the globs; PB-123, with the
                       consequence on its row.
                       S15 — aiGapService.analyzeDebounced never settles a superseded promise
                       (lib/services/process-service.ts:175-199). In scope, pre-existing, and
                       deliberately not fixed: settling it means inventing an answer for the
                       superseded caller. S15 moves the await out of the guard so it can no
                       longer wedge anything, and says so in the code.
                       S15 — the one write an import echoes (importXML clears the command stack,
                       which fires commandStack.changed). Pre-existing and bounded: the echoed
                       write carries the stamp the server has just issued and stores the state
                       already there.
                       S15 — the two 5-minute e2e failures. On this tree they are a disabled
                       "Bridge gaps with AI" (alignment-workspace.tsx:253-262 gates it on a unit
                       having a goal), NOT the LLM credit the handoff and Pass 12 name. Whether
                       the Target State step fails to store a goal or stores it on another unit
                       is not established here and is not F9's.
                       S8 step 5 — the _score_unit docstring in services/api/alignment_router.py. Gated
                       and outside this design's globs; carried on PB-109's row.
                       S10 step 4 — the sibling status gate is components/shared/draft-action-card.tsx:64,
                       outside the globs. Left unchanged, as that step itself instructs.
                       S11 — "Replace steps from diagram" (seed_from_process, :844) still flattens a
                       branching diagram. Deliberately not blocked; carried on PB-111's row.
                       S12 — the wizard footer is NOT gated on scopeReady; three lower-case "sign-off"
                       strings in the review screen's prose describe the activity and are left standing.
                       S13 — the plan's key-handler.test.ts. Its step 1 is struck and landed in b667baa;
                       lib/workshop/key-intent.ts IS that extraction and key-intent.test.ts covers it.
                       Writing it would be a second predicate and a third copy of the boilerplate.
                       S13 — the plan's ">= 10 icon buttons" floor. The tree has 5. Shipped as >= 4,
                       with a second floor on the sweep's own file count so a broken walk still reads
                       as broken.
                       S13 — no allowlist in the icon-button sweep. Nothing needs one, and an entry
                       that can never match is a lie rather than insurance.
                       PB-061's mandatory rejection reason — no endpoint has a reason field.
Known red, declared:   PB-113 — tsc 38 / eslint 543 absolute counts. Ratcheted, not zeroed, and the
                       reason next build cannot run.
                       PB-109 — Open, blocked on PB-108; owns S8's docstring and the initiative_draft.py
                       F7 residue.
                       PB-110 — manual initiative authoring; S10 closed the reversible half only.
                       PB-111 — element_meta is still orphaned by a regeneration and the two seed buttons
                       still flatten. S11 is containment only.
                       PB-105 — Open. The /handoff route is STILL NOT BUILT.
                       PB-093 — Open. Projector-safe theme, large type, labelled controls. S13's F16 is
                       REACHABILITY and does not close it; the commit body says so.
                       PB-063 — CLOSED and archived at docs/PRODUCT_ARCHIVE.md:179 since 2026-11-25.
                       S13 verified it and changed nothing.
                       The heatmap rows' keyboard unreachability (Pass 5), pre-existing and unfiled.
                       S13 is the keyboard slice and deliberately did not widen to it.
                       draft-action-card.tsx's docstring and its border-emerald-500/40 (Pass 7). Unowned.
                       The breadcrumb defect (Pass 3), still unfiled and in F13's family.
Gates run (S14):       ci-web.yml's three steps, extracted from the workflow, with BOTH
                       .next/dev/types and .next-sso-required cleared first (PB-120: the second makes
                       lint read 591 instead of 14):
                         Unit (npm test)                 207 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       API suite (Postgres 5434 + Fuseki 3030 up)           432 passed — S14 changes no
                         Python; run to show it changed nothing
                       ruff==0.15.20:  ruff check . → All checks passed!
                                       ruff format --check . → 170 files already formatted
                       bash .githooks/process-gate kg check                 green, 431 / 177 / 113
                       npx playwright test --project=chromium:
                         before S14   8 failed, 2 skipped, 0 passed — 7 of the 8 on one wrong button name
                         after S14    3 passed (consultant-parallel-discovery, ask-show-and-tell,
                                      process-actor-method), 2 skipped (no Keycloak), 4 failed and every
                                      one named in Pass 12 with a cause that is not a selector: the LLM
                                      has no credit (x2), the membership gate 404s a non-participant,
                                      and PB-122
                       apps/web/playwright.config.ts: NOT touched by S14. It is gated and outside this
                         design's seventeen globs; PB-118 and PB-119 changed it under their own records.
Gates run (S15):       ci-web.yml's three steps, extracted from the workflow, with BOTH
                       .next/dev/types and .next-sso-required cleared first:
                         Unit (npm test)                 222 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       API suite (Postgres 5434 + Fuseki 3030)            438 passed (432 before)
                       ruff==0.15.20:  ruff check . → All checks passed!
                                       ruff format --check . → 171 files already formatted,
                                       after process_router.py was formatted BY NAME
                       bash .githooks/process-gate kg check                ✅ 435 / 179 / 115
                       npx playwright test --project=chromium --workers=1
                         before (tree at 65ef233)  4 passed, 4 failed, 2 skipped
                         after                     4 passed, 4 failed, 2 skipped
                         Same four passing, same four failing, same four causes. The
                         --workers=1 reading is the one quoted: at Playwright's default 4
                         workers against one next dev, 7 of 10 fail on createEngagementViaUi's
                         15s toHaveURL — measured cold (0 passed / 8 failed) and warm
                         (1 passed / 7 failed). The same spec alone passes in 19.2s. Declared
                         in Pass 14; nothing in S15 changes it.
                       scope, checked with the gate's own matcher and not fnmatch (trap 6):
                         pg._any(path, pg.design_scope(text)) → IN for all eight paths S15
                         touches; OUT for components/shared/status-banner.tsx,
                         apps/web/playwright.config.ts and services/api/agents_router.py, none
                         of which is touched.
Browser walk (S15):    next dev on 3100 + API on 8000, /health
                       {"status":"ok","fuseki":true,"postgres":"ok"}. eng-4fc9d2e4 (Globex
                       Telecom, a throwaway the e2e suite created), O2C, BPMN tab, 1280x900.
                       Selection and viewport survive a command; the audit-row count for one
                       six-command burst falls 6 -> 1; a competing write produces the 409
                       banner (role="alert", aria-live="assertive", data-variant="error") with
                       its Reload control, and the reload clears it. Console on that route:
                       only Chrome's own notices for the two 409 responses.
                       NOTHING ELSE DISTURBED: the walk wrote to eng-4fc9d2e4 only, which the
                       suite had created minutes earlier; eng-a774560a and eng-f27e122e were
                       not opened.
GitHub Actions:        still has executed nothing. Measure the lead with
                       `git rev-list --count origin/main..HEAD`; unpushed.
```

## Pass 16 — findings: 0

Scope: PB-105 against this design, by reading the change in the eleven files, against slice S12. The sign-off above is for this design's own work and is not repeated.

S12 kept the sign-off name off step 7 until PB-105 built it. It is built, so the name returns, and `nav-truth.test.ts` still pins the stepper's label to the page's own title. Step 7 is still gated on a loaded process like its neighbours.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
