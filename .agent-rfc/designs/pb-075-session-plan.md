---
status: active
scope:
  - apps/web/lib/workshop/session-plan.ts
  - apps/web/lib/workshop/session-plan.test.ts
  - apps/web/components/workshop/session-prepare.tsx
  - apps/web/components/workshop/workshop-workspace.tsx
  - apps/web/e2e/lib/demo-recording-flow.ts
---
# A workshop session has a plan

## Problem

Workshop builds one slide per activity and the Ask rail asks about every step. A consultant cannot limit the session to a sub-process, a function unit, an attendee, or steps that differ from the baseline. No selection is treated as every step.

## Approach

- A session plan names sub-process codes (APQC L2/L3, or steps with no code), function units, attendees, and whether only changed steps are in. Attendee function units come from the participant record and join the unit filter.
- No selection is not prepared. It does not mean every step. A prepared plan that matches nothing is a stated miss, not an empty successful deck.
- Slides, the agenda count, Ask prompts, and step capture use the steps that match. A stream with no matching step is left out and named. The plan lasts for the visit. It is not stored on the engagement.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — The plan tests cover an empty plan, one sub-process, a function unit, changed steps, an attendee's units, and an attendee with no unit.
- P7 applies — No `any`. The prepare screen and the workshop stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The full catalog is not produced by leaving the plan empty.
- P14 n/a — No fixture re-pin. The demo script starts the session after one sub-process is chosen.
- P15 applies — "Not prepared", "no step matches", and a counted session are different results.
- P16 applies — Start stays on the prepare screen until the plan has at least one step. Changing the plan returns to that screen.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — An empty plan is not every step. No matching step is not a ready deck.
- `aggregates-name-their-scope` — The slide count is the session plan, and the agenda names that plan.
