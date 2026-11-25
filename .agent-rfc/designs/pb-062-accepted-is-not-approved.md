---
status: active
scope:
  - apps/web/lib/review/queue-status.ts
  - apps/web/lib/review/queue-status.test.ts
  - apps/web/lib/types/index.ts
  - apps/web/lib/services/review-service.ts
  - apps/web/components/review/review-queue-table.tsx
  - apps/web/components/review/review-summary-cards.tsx
---
# A consultant-accepted draft is not Approved

## Problem

The review queue sets `approvalStatus` to `approved` for a solution option or initiative whose own status is `accepted`. `buildSummary` then counts those rows in Approved, next to streams and teleology a stakeholder signed off.

## Approach

- A consultant-accepted option or initiative uses the review status `accepted`. Stakeholder sign-off stays `approved`.
- The summary counts `accepted` on its own field. It does not add those rows to `approved`.
- The queue badge says "Consultant accepted". The Approved card stays the stakeholder count. A separate card names the consultant-accepted count.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — `queue-status.test.ts` covers the status, the two counts, and the label.
- P7 applies — The new status is a string union member. No `any`. The review components stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The Approved count is not increased by renaming the field. The status written for these rows is `accepted`.
- P14 n/a — No fixture re-pin.
- P15 applies — `accepted` and `approved` are different fields and different labels. A consultant-accepted count of 0 is not an Approved count.
- P16 applies — Approve and Reject stay on `in_review` items. These rows are not given that action.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — Consultant accepted and stakeholder approved are not one status and not one count.
