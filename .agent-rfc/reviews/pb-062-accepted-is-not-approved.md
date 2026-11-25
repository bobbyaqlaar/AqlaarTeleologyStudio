# Review — pb-062-accepted-is-not-approved

Design: `.agent-rfc/designs/pb-062-accepted-is-not-approved.md`

**Files:** `apps/web/lib/review/queue-status.ts`, `apps/web/lib/review/queue-status.test.ts`, `apps/web/lib/types/index.ts`, `apps/web/lib/services/review-service.ts`, `apps/web/components/review/review-queue-table.tsx`, `apps/web/components/review/review-summary-cards.tsx`

## Pass 1 — findings: 0

- `ambiguous-signals` — OK. `consultantAcceptedStatus()` is `accepted`. The label is "Consultant accepted". `summariseReviewStatuses` keeps one `approved` and two `accepted` as 1 and 2. The queue writes that status for accepted options and initiatives. Streams and teleology still pass through their own approval status.
- Approve and Reject still render only for `in_review`. A consultant-accepted row does not get those buttons.
- The resubmit link, `aria-live`, and the five-endpoint rebuild were not this slice. They stay in the R-16 note.

The review page was not clicked. Port 3001 was not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one status function and one summary function
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-062 archived; the other R-16 notes stay
Group 5 · Intuitive UI                [x] checked — Consultant accepted card and badge
Group 6 · Signal integrity            [x] checked — accepted and approved are different counts
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `cd apps/web && npm test` (125 passed). No API files changed. GitHub has not run this main.
