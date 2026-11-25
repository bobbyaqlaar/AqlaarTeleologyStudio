---
status: active
scope:
  - services/api/stream_scope.py
  - services/api/tests/test_stream_scope.py
  - services/api/engagements_router.py
  - services/api/alignment_router.py
  - apps/web/lib/scope/stream-scope.ts
  - apps/web/lib/scope/stream-scope.test.ts
  - apps/web/lib/constants/navigation.ts
  - apps/web/lib/honest-load.test.ts
  - apps/web/lib/services/review-service.ts
  - apps/web/components/workshop/workshop-workspace.tsx
  - apps/web/components/review/review-workspace.tsx
  - apps/web/components/engagements/engagement-card.tsx
  - apps/web/app/engagements/[id]/connectors/page.tsx
---
# A disabled stream stays out of the workshop

## Problem

`enabled: false` is stored, then ignored. `firstLoadedStream` falls back to a disabled loaded stream. Workshop, review, connectors, and the alignment report still include it. Progress marks process or teleology done from a disabled stream. The engagement card counts every stream and, when the list is empty, prints `/5`. Review titles use the catalog name, not the saved label.

## Approach

- `stream_is_enabled` is the one rule: a missing config or a missing `enabled` stays on; `enabled: false` is off.
- The first loaded stream is the first enabled loaded stream, or null. Workshop, review, connectors, and alignment omit disabled streams. Progress evidence for process and teleology uses enabled streams only.
- The card prints loaded/in-scope. An empty in-scope list is `0/0`, not `0/5`.
- Review names a stream with its saved label.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — Web tests cover the fallback, the tally, and the label. The API test covers a disabled stream's evidence.
- P7 applies — No `any`. Client components stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route. Alignment omits a disabled stream before an agent reads the report.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The off flag is the filter. The card does not substitute 5.
- P14 n/a — No fixture re-pin.
- P15 applies — Off is not on. `0/0` is an empty scope, not five assumed streams. A saved label is not the catalog name.
- P16 applies — The config panel still turns a stream back on. Artefacts are not deleted.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — `enabled` and `label` are what the workshop, review, alignment, and progress use.
- `single-source-of-truth` — One enabled check on the API and one on the web.
