---
status: active
scope:
  - services/api/stream_scope.py
  - services/api/tests/test_stream_scope.py
  - services/api/engagements_router.py
  - apps/web/lib/scope/step-complete-label.ts
  - apps/web/lib/scope/step-complete-label.test.ts
  - apps/web/components/shell/engagement-stepper.tsx
---
# A step check covers every loaded stream

## Problem

`/progress` marks Current Flow, Data Model, and Target State done when any one enabled stream has a tag, a mapped class, or a non-empty teleology row. The stepper then shows a check for the whole engagement.

## Approach

- `all_streams_covered` is true only when the required set is non-empty and every required stream is covered. An empty set is not complete.
- Current Flow and Target State require that of every enabled stream whose baseline is loaded. Data Model requires it of those streams that are not custom. Gap Analysis stays the combination of those flags.
- A check on those steps is labelled "complete for every loaded stream in scope".

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — `all_streams_covered` tests one covered stream against two required, all covered, and an empty set. The label test covers a complete step and an incomplete one.
- P7 applies — No `any`. The stepper stays a client component.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The check is not turned on by shrinking the required set to the streams that already have evidence.
- P14 n/a — No fixture re-pin.
- P15 applies — An empty required set is false, which is "not complete", not "every stream covered".
- P16 applies — The steps stay reachable once scope is done. The check is the only change.

## Deviations

none

## Dependencies

none

## Levers

- `aggregates-name-their-scope` — The check is every loaded stream in scope, and the step says so.
