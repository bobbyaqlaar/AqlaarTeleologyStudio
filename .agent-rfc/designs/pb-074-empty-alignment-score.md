---
status: active
scope:
  - services/api/alignment_router.py
  - services/api/agents_router.py
  - services/api/reality_router.py
  - services/api/tests/test_alignment_score.py
  - services/api/tests/test_step6_initiatives.py
  - services/api/tests/test_reality_diff.py
  - apps/web/lib/types/index.ts
  - apps/web/lib/alignment/feedback-label.ts
  - apps/web/lib/alignment/feedback-label.test.ts
  - apps/web/lib/alignment/gap-priority.test.ts
  - apps/web/components/alignment/alignment-detail-panel.tsx
  - apps/web/components/alignment/alignment-workspace.tsx
  - apps/web/components/reality/reality-workspace.tsx
---
# An empty alignment is not a score of 10

## Problem

Alignment awards 10 feedback points when open comments are 0. A stream with no goals, no steps, no classes, and no comments therefore scores 10. Gap-bridge reads that report and still runs when the stream has no goals. Reality prints "Steps with weak teleology link 0" when no teleology has been recorded.

## Approach

- Feedback points are 0 when the unit has no comments. They are `max(0, 10 - 2 * open)` only when a comment count is greater than 0. The evidence carries `commentCount`.
- The breakdown says "No feedback filed" when that count is 0. It says "Feedback resolved" and shows the points when comments exist.
- Bridge gaps returns 409 "Add a goal before bridging gaps." when no unit on the stream has a goal. The button is disabled for the same fact.
- Reality carries `teleologyRecorded`. When it is false the header says "No teleology yet" and does not print the unlinked count.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — Feedback points, the goal check, the teleology flag, and the feedback label each have a test.
- P7 applies — New fields are a bool and an int. No `any`. The panels stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — The bridge route still uses the existing gateway. It refuses before that call when there are no goals.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The 0-comment case is not awarded the resolved-feedback points. The button disable is not the only guard.
- P14 n/a — No fixture re-pin. The gap-priority fixture gains `commentCount` so it still type-checks.
- P15 applies — No comments and many open comments are different. No teleology and zero weak links are different. A score of 0 is the empty case.
- P16 applies — The button explains why it is disabled. The API still refuses.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — Zero comments is not resolved feedback. An unrecorded teleology is not a count of zero weak links.
