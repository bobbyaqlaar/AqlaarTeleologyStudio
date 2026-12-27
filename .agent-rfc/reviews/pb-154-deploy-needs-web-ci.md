# Review — pb-154-deploy-needs-web-ci

Design: `.agent-rfc/designs/pb-154-deploy-needs-web-ci.md`

**Files:** `.github/workflows/cd-production.yml`, `cd-staging.yml`, new
`.github/scripts/require-ci-success.sh`,
`services/api/tests/test_ci_workflow_refs.py`, docs, `handoff.md`, the
knowledge-graph fixture. All in scope.

## Measurements

- The last six pushes to `main`: both CIs ran on each, and web finished first each time.
- **Red first:** 9 failed, 8 passed before the change; 17 passed after.
- **The script against GitHub:** `bfad28b`, web CI green: exit 0. `73db057`, not
  pushed, so no run: asked twice, exit 1. GitHub holds no failed web CI push
  run, so that answer is tested with a fake `gh` only.
- **Mutations**, in a scratch copy, sha256 checked after each restore: 15 of 15
  fail. Workflows: either one does not ask; the wrong CI; another commit; may
  fail quietly; no permission; the web CI stops running on pushes. Script: a
  failed CI or running out of time passes; no answer ends it, or counts as
  success; a failed CI is asked again; the commit, branch or event is dropped.
- `shellcheck` clean; both workflows parse as YAML.

## Pass 1 — findings: 2

1. **`failure-is-not-a-result`: one failed call to GitHub would have refused a
   good commit.** No answer is now asked again, within the same limit.
2. **`grep-for-siblings`: a path filter on the web CI would leave commits with
   no run**, and every deploy waiting 15 minutes to fail. The test pins the
   unfiltered trigger.

## Pass 2 — findings: 0

Scope: the whole diff. One trigger, so one deploy per commit. The check runs
before any login or build. PB-153's switch and PB-070's refusal are unchanged
and still tested. Declared: "AgentSmith gates" is a third workflow and is not
asked for; the owner named the web CI.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one script for both workflows.
Group 2 · Quality / safety            [x] checked — only `completed success` goes on; the wait is bounded.
Group 3 · Architecture / hygiene      [x] checked — no action or package added. PB-154 archived.
Group 4 · Process                     [x] checked — design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — a refusal is red and names the workflow, commit and state.
Group 7 · Auth & session integrity    [x] checked — the job's own token, read-only access to runs.

Tests added:           9
Mutation-checked:      yes — 15 of 15.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on 73db057 + this change.
                         API  565 passed, 1 skipped (556 before)
                         ruff check and format, shellcheck: clean on the changed files
                         burndown: MATCH
                         kg check: green after the rebuild
                         Not run: web suites (no web file changed); the workflow on GitHub (nothing pushed, deploys off).
```
