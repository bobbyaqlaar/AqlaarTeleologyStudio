# Review — pb-075-session-plan

Design: `.agent-rfc/designs/pb-075-session-plan.md`

**Files:** `apps/web/lib/workshop/session-plan.ts`, `apps/web/lib/workshop/session-plan.test.ts`, `apps/web/components/workshop/session-prepare.tsx`, `apps/web/components/workshop/workshop-workspace.tsx`, `apps/web/e2e/lib/demo-recording-flow.ts`

## Pass 1 — findings: 0

- `ambiguous-signals` — OK. `slidesForPlan` with an empty plan returns no slides. One L3 code keeps `Task_3_4_1_1` and drops the other step. An attendee with no function unit is `no-steps`, and the reason names the participant record. Changed-only and a function unit each keep one step.
- `aggregates-name-their-scope` — OK. The counter says "in this session" and the agenda prints the sub-processes, function units, changed-step filter, and attendee names that produced it. A stream with no matching step is named and omitted.
- Ask keeps a prompt for a step only when that step is in the plan. An unlinked objective stays out unless its function unit is in the plan. Step capture is the visible step slide, which is a plan step.
- The plan is held for the visit. It is not stored on the engagement. The next visit starts on Prepare again, which is not the full catalog.
- The recorded demo chooses the first sub-process before it expects the deck. Playwright was not run.

The prepare screen was not clicked. Ports 3001 and 8000 did not answer.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one plan function feeds slides, Ask, and the agenda
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-075 and PB-085 archived
Group 5 · Intuitive UI                [x] checked — Start stays off until a step matches
Group 6 · Signal integrity            [x] checked — empty is not every step; no match is not a ready deck
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `cd apps/web && npm test` (145 passed). Playwright was not run. GitHub has not run this main.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `demo-recording-flow.ts`. The sign-off above is for this design's own work and is not repeated.

Two lines change, both in scene 6: the button's name and the address it leads to. The session plan steps before it are untouched.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
