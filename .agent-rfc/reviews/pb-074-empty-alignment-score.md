# Review — pb-074-empty-alignment-score

Design: `.agent-rfc/designs/pb-074-empty-alignment-score.md`

**Files:** `services/api/alignment_router.py`, `services/api/agents_router.py`, `services/api/reality_router.py`, `services/api/tests/test_alignment_score.py`, `services/api/tests/test_reality_diff.py`, `services/api/tests/test_step6_initiatives.py`, `apps/web/lib/types/index.ts`, `apps/web/lib/alignment/feedback-label.ts`, `apps/web/lib/alignment/feedback-label.test.ts`, `apps/web/lib/alignment/gap-priority.test.ts`, `apps/web/components/alignment/alignment-detail-panel.tsx`, `apps/web/components/alignment/alignment-workspace.tsx`, `apps/web/components/reality/reality-workspace.tsx`

## Pass 1 — findings: 0

- `ambiguous-signals` — OK. `feedback_points(0, 0)` is 0. `feedback_points(0, 2)` is 10. The panel says "No feedback filed" and prints "none" when `commentCount` is 0, and "Feedback resolved" with `n/10` when comments exist. `teleology_was_recorded` is false for an empty objective list and for an objective with no goals, gaps, or ambitions. Reality prints "No teleology yet" for that flag and prints the unlinked count only when the flag is true.
- The bridge route returns 409 "Add a goal before bridging gaps." when `stream_has_goals` is false. The button is disabled with the same sentence. The refusal is before the model call.
- The agent text says "no feedback filed" when the comment count is 0, and "N open of M comments" when comments exist.
- PB-077 is not started.

The pages were not clicked. Ports 3001 and 8000 were not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one feedback function, one goal check, one teleology flag
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-074 archived; PB-077 stays open
Group 5 · Intuitive UI                [x] checked — No feedback filed, No teleology yet, disabled bridge
Group 6 · Signal integrity            [x] checked — no comments, resolved comments, and open comments differ
Group 7 · Auth & session integrity    [x] checked — bridge stays consultant-only
```

Gates run: `pytest services/api/tests/test_alignment_score.py services/api/tests/test_reality_diff.py services/api/tests/test_step6_initiatives.py` (14 passed). `cd apps/web && npm test` (123 passed). `ruff check` on the three routers and the three tests passed. GitHub has not run this main.
