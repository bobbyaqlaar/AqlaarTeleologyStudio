# Review — pb-104-t3-governance-ci

Design: `.agent-rfc/designs/pb-104-t3-governance-ci.md`

**Files:** `services/api/tests/test_governance_ci.py`

## Pass 1 — findings: 0

- `gate-integrity` — OK. `agentsmith-gates.yml`, `ci-python-fastapi.yml`, and `eval-security.yml` have no `continue-on-error` key and no `|| true`. The test fails if either returns. `eval-fairness.yml` is not in that list. Its opt-in stays.
- `guards-must-be-able-to-fail` — OK. A sample `|| true` line and a `continue-on-error` line are both reported.
- `ambiguous-signals` — OK. The test does not treat a clean workflow as a passing `kg check` or a passing `rules check`. Local `kg check` exits 1. Local `rules check` exits 1 against AgentSmith 4.0.1. CI installs the v3.0.0 action. The rewritten graph was not committed. Security check exits 0 with declared gaps and not-applicable controls; that is the same split PB-101 already records.

The bypass sweep, `pre-commit`, and `pre-push` stay the G3 gap. PB-104 stays open. GitHub has not run this main.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one scanner, used by both tests
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package; no workflow edit
Group 4 · Process                     [x] checked — PB-104 stays open; G3 stays a gap
Group 5 · Intuitive UI                [x] checked — no screen
Group 6 · Signal integrity            [x] checked — no bypass is not a green kg or rules check
Group 7 · Auth & session integrity    [x] checked — no auth change
```

Gates run: `pytest services/api/tests` (222 passed). `ruff check` on the new test passed. No web files changed. GitHub has not run this main.
