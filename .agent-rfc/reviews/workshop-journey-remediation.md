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
  ("never run on this `main`") also stays true, because this `main` is 44
  commits unpushed, so GitHub has still run nothing. Only the "`:190` calls"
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

## Sign-off

Covers **S4 only**. S5–S15 have not landed under this design; this block is
rewritten to the cumulative state as each lands.

```
Group 1 · DRY & shared code           [x] checked — the workflow scanner is not a clone of test_governance_ci.py's; same shape, different question, deliberately unmerged
Group 2 · Quality / safety            [x] checked — guard shown red then green; no undeclared PyYAML dependency
Group 3 · Architecture / hygiene      [x] checked — one stale clause at docs/review-levers.md:121 recorded and carried to S5, which edits that same section; docs/** is outside this design's scope
Group 4 · Process                     [x] checked — one slice, one commit, both trailers, design record pre-existing
Group 5 · Intuitive UI                [x] n/a — no screen, component, route or rendered control in either file
Group 6 · Signal integrity            [x] checked — the non-empty guard was fired over an empty directory, not argued
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path touched

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable        n/a — nothing to operate
  works-at-real-viewport-sizes               n/a — nothing renders
  matches-the-existing-component-language    n/a — no component
  Declared, not ticked, per this record's standing obligation.

Tests added:           services/api/tests/test_ci_workflow_refs.py (1) — test_every_called_workflow_exists
Mutation-checked:      yes — the collector over an empty directory collects [], the non-empty
                       assertion raises, and the membership assertion alone would have returned
                       True. Also the real mutation: the test fails on the workflow as it stood
                       (1 failed, naming :190) and passes on the fixed one (1 passed).
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — one CodebaseFile node added for
                       the new test (symbols local_workflow_refs, test_every_called_workflow_exists).
                       bash .githooks/process-gate kg check → green. 412 tracked files when the
                       rebuilt fixture was staged and the new test still untracked; 413 re-run
                       after the commit, and the fixture does not move again.
Gates run:             cd apps/web && npm test                        168 pass, 0 fail
                       API suite (Postgres 5434 + Fuseki 3030 up)     398 passed (397 baseline + 1)
                       ruff==0.15.20 check + format --check (new file) clean
                       plan's yaml job-list check                     exit 0; eval-ttft-live absent
Not run:               Playwright — ots-keycloak-1 is stopped and sso-required fails closed without
                       Keycloak on 8081. Nothing in S4 renders. No browser walk is claimed.
                       Full npx tsc --noEmit / npm run lint — red at HEAD by design (45 / 543,
                       PB-113); the S5 ratchet is what makes them a gate.
GitHub Actions:        still has run nothing. The cause this slice removes is removed, but this
                       main is 44 commits unpushed, so no row anywhere may yet be called CI-green.
```
