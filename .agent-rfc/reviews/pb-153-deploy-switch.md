# Review — pb-153-deploy-switch

Design: `.agent-rfc/designs/pb-153-deploy-switch.md`

**Files:** `.github/workflows/cd-production.yml`, `cd-staging.yml`,
`services/api/tests/test_ci_workflow_refs.py`, `README.md`, docs, `handoff.md`,
the knowledge-graph fixture. All in scope.

## Measurements

- The last four runs of CD: Production Deploy, 2026-12-27: all `failure`. The
  repository lists no variables or secrets, and has one environment, `production`.
- **Red first:** the new test failed on the old workflows, on the missing switch.
- **Mutations**, in a scratch copy, sha256 checked after each restore: 8 of 8
  fail. The switch removed (production; staging); staging on production's switch;
  the CI result ignored; `||` for `&&`; the refusal exits 0; it may fail quietly;
  it is removed.
- Both files parse as YAML and the conditions read back as written.

## Pass 1 — findings: 2

1. **`grep-for-siblings`: staging had the same fault.** It gets its own switch.
2. **`declared-vs-enforced`: nothing tested PB-070's refusal.** Two docs promise
   it. The new test pins it in both files.

## Pass 2 — findings: 0

Scope: the whole diff. With the switch off the run is skipped, not green, so PB-070's promise holds. No CI gate changed. Only the Python CI
starts a deploy, as before: a red web CI does not stop one. That matters only
once a deploy is switched on; declared, not changed here.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — GitHub's own variables; one test covers both files.
Group 2 · Quality / safety            [x] checked — off, on without a command, and on with one each do one thing.
Group 3 · Architecture / hygiene      [x] checked — no action, script or package added. PB-153 archived.
Group 4 · Process                     [x] checked — design first; red first; staged by explicit path.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — skipped is "not set up", failed is "wrong".
Group 7 · Auth & session integrity    [x] checked — no secret is read earlier or printed.

Tests added:           1
Mutation-checked:      yes — 8 of 8.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on bfad28b + this change.
                         API  556 passed, 1 skipped (555 before)
                         ruff check and format: clean on the changed file
                         burndown: MATCH
                         kg check: green after the rebuild
                         Not run: web suites (no web file changed); the workflow on GitHub (it takes effect once on main).
```
