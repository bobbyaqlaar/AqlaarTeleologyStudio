---
status: active
scope:
  - services/api/reality_router.py
  - services/api/tests/test_reality_diff.py
  - apps/web/lib/types/index.ts
  - apps/web/lib/process/steps-empty-copy.ts
  - apps/web/lib/process/steps-empty-copy.test.ts
  - apps/web/components/reality/reality-workspace.tsx
  - apps/web/components/process-model/process-model-workspace.tsx
---
# An untouched baseline is not a removal

## Problem

Reality compares the disk baseline with the stored process. A stream whose baseline is loaded and whose process has never been stored has no steps, so every baseline step is `removed` and the diff reads +0 / −140. The Steps tab says "No steps yet" for that same baseline.

## Approach

- `compare_to_baseline` returns the baseline as the current picture, with empty added, removed, and changed lists, when no process state has been stored. `customised` is false. A stored process keeps the existing comparison, and `customised` is true.
- Reality says "Not customised" instead of a diff count when `customised` is false. It does not badge those steps removed.
- A native or copied stream with an empty actor-method list says the baseline is loaded and the list has not been seeded. A custom process with no steps still says there are no steps.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — `test_reality_diff.py` covers an unstored baseline and a stored removal. The steps copy test covers a loaded baseline and a custom process.
- P7 applies — The new field is a bool. No `any`. The Steps component stays a client component.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — An absent process state cannot become a list of removals. A stored empty process still can.
- P14 n/a — No fixture re-pin.
- P15 applies — `customised` false is not a measured diff of zero. The Steps sentence for a baseline is not the sentence for a custom process.
- P16 applies — The Steps screen still offers Seed from baseline. A stakeholder sees that the list has not been seeded.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — Not customised is not a removal and not a measured zero diff.
- `failure-is-not-a-result` — An absent process state is not a list of removed steps.
