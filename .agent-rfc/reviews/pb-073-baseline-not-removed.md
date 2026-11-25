# Review — pb-073-baseline-not-removed

Design: `.agent-rfc/designs/pb-073-baseline-not-removed.md`

**Files:** `services/api/reality_router.py`, `services/api/tests/test_reality_diff.py`, `apps/web/lib/types/index.ts`, `apps/web/lib/process/steps-empty-copy.ts`, `apps/web/lib/process/steps-empty-copy.test.ts`, `apps/web/components/reality/reality-workspace.tsx`, `apps/web/components/process-model/process-model-workspace.tsx`

## Pass 1 — findings: 0

- `ambiguous-signals` — OK. `customised` false returns the baseline and empty added, removed, and changed lists. Reality prints "Not customised" for that flag. A stored process that drops a step still returns that step in `removed`.
- `failure-is-not-a-result` — OK. An empty stored reality is not what the unstored path returns. The unstored path does not invent removals.
- The Steps sentence for a native or copied stream names the loaded baseline and the unseeded list. A custom process with no steps still says there are no steps. Seed from baseline stays on the screen for a consultant.

The pages were not clicked. Ports 3001 and 8000 were not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one compare function, one empty-list sentence
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-073 archived
Group 5 · Intuitive UI                [x] checked — Not customised, and the seed sentence
Group 6 · Signal integrity            [x] checked — unstored, stored-equal, and stored-removed are different
Group 7 · Auth & session integrity    [x] checked — no role change; seed stays consultant-only
```

Gates run: `pytest services/api/tests/test_reality_diff.py` (2 passed). `cd apps/web && npm test` (121 passed). `ruff check` on the reality router and the new test passed. GitHub has not run this main.
