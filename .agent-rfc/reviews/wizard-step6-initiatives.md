# Review — wizard-step6-initiatives

Design: `.agent-rfc/designs/wizard-step6-initiatives.md`

**Files:** `services/api/initiative_draft.py`, `services/api/agents_router.py`, `services/api/tests/test_step6_initiatives.py`, `apps/web/components/initiatives/*`, `apps/web/app/engagements/[id]/initiatives/page.tsx`, `apps/web/lib/types/index.ts`, `apps/web/lib/constants/value-streams.ts`, `apps/web/lib/services/review-service.ts`, `apps/web/components/review/review-queue-table.tsx`, `apps/web/lib/shell-type.test.ts`, `apps/web/lib/initiatives-step6.test.ts`, `docs/SPECS.md`

## Pass 1 — findings: 1

- `no-redundant-artifacts` — **finding:** `agents_router.py` imported `validate_stream` and never called it. Import removed.
- Other levers in groups 1–7: OK or N/A for this slice (no new package, no auth-channel change, no fixture re-pin, custom streams validated before insert, heuristic vs AI vs empty named apart, accepted rows kept, LLM failure does not wipe drafts).

## Pass 2 — findings: 0

Re-read after the unused import removal.

- Group 1 — OK. One draft normalizer. Labels come from `FUNCTION_UNIT_DEFAULTS` and `STREAM_LABELS`.
- Group 2 — OK. `validate_stream_or_custom` plus report membership. Two-stream `409` kept. Consultant gate unchanged.
- Group 3 — OK. `docs/SPECS.md` §5.2 now says initiative draft degrades to heuristics.
- Group 4 — OK. Design written before the slice. Step 6 tests assert stored rows.
- Group 5 — code matches StatusBanner, StreamChipBar, WizardFooter, status tokens. Browser not run in this pass (no dev server). See Pass 3.
- Group 6 — OK. `source=heuristic` vs `heuristic+openrouter` vs per-row `openrouter`. Empty redraft does not delete prior drafts. Chip miss copy differs from the global empty state.
- Group 7 — N/A. No cookie or session change.

## Pass 3 — findings: 2

Browser, 2026-11-23. `eng-66d8348d` (six processes, custom Claims Intake) and `eng-494121e3` (one process).

- First load crashed: `InitiativesWorkspace` read `visible` before initialization. Page 500, shell "Could not load engagement." Fixed. `apps/web/lib/initiatives-step6.test.ts` asserts the declaration order.
- After the fix, draft with AI unavailable returned one heuristic candidate and did not 502. Accept recorded it. One loaded process disabled draft and named the two-process rule. Continue opened `/engagements/[id]/review`.
- `intuitive-journey` — **finding:** the heuristic sentence still prints the raw id `custom-claims-intake`. The chips say Claims Intake.
- `keyboard-and-screen-reader-operable` — **finding:** Accept sits under the sticky `WizardFooter` until the page is scrolled. The first click hit Continue.
- The Cursor browser "1 issue" badge was `data-cursor-ref` on the hydrated DOM. Not an app defect.

This pass is last. The sign-off below is not a clean voucher until a later pass finds 0.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 3 and Pass 4 walked two levers to a finding and back; five are unwalked. Split below
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer, or session change

Tests added:           services/api/tests/test_step6_initiatives.py (7), apps/web/lib/initiatives-step6.test.ts
Mutation-checked:      not run — 409, custom stream, and bad-stream drop asserted directly
Fixtures re-pinned:    n/a — no pinned eval fixture
Gates run:             npm test 112 pass; pytest test_step6_initiatives.py plus steps 1–5: 30 pass. Browser 2026-11-23 on eng-66d8348d after the shell and label fixes.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen to a finding and back — the only two levers in
  the six wizard records that were:
  - `intuitive-journey`. Pass 3 `:30` found the heuristic sentence printing the
    raw id `custom-claims-intake`; Pass 4 `:88` reads the engagement's
    `value_streams_config` label ("Claims Intake 10/100").
  - `keyboard-and-screen-reader-operable`. Pass 3 `:31` found Accept under the
    sticky `WizardFooter`, where the first click hit Continue; Pass 4 `:89` has
    Accept inside the scrolling `main` and clear of it (Accept bottom 377,
    footer 540).
- Walked in code, not on a screen, Pass 2 `:20` —
  `matches-the-existing-component-language`. `StatusBanner`, `StreamChipBar`,
  `WizardFooter` and the status tokens are named in the source; that pass states
  the browser was not run.
- Walked at one size only, Pass 4 `:89` — `works-at-real-viewport-sizes`.
  `AppShell` is `h-dvh` with `main` as the scrollport. One reading, not a range.
- Not walked, and not claimed: `failure-is-not-a-result` (the empty-redraft case
  is recorded at Pass 2 `:21` under Group 6's `ambiguous-signals`, not as three
  renderings), `irreversible-needs-confirmation` (Accept and Dismiss were not
  walked as irreversible actions by any pass here),
  `no-double-submit`, `denied-vs-missing`, `stale-data-is-labelled`.
- Not walkable from this repo's tooling (Step 2.4):
  `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
  `matches-the-existing-component-language` are hand checks here, not gates.
  The trigger that would bring someone back to them is the first gate that
  drives a browser; today none does — `docs/review-levers.md` § Repo gates,
  E2E row.

## Pass 4 — findings: 0

- `one-catalog` — OK. The heuristic sentence uses the engagement's `value_streams_config` label. The id stays on `streams`. A new draft on `eng-66d8348d` reads "Claims Intake 10/100". The accepted row kept the sentence stored before this fix; draft replacement does not rewrite accepted rows.
- `keyboard-and-screen-reader-operable` — OK. `AppShell` is `h-dvh` and `main` is the scrollport (`min-h-0 flex-1 overflow-auto`). Footer top meets main bottom. Accept, scrolled into view, is inside main (bottom 377, footer 540) and is not covered.
- `test-the-contract` — OK. The unit test asserts the label is in the narrative and the raw id is not. The draft integration test asserts the same on the response. `initiatives-step6.test.ts` asserts the shell scroll classes. Web suite: 112 pass. Step API tests: 30 pass.
- `ambiguous-signals` — OK. An accepted row's old sentence is history. A new draft is the label. Those are different rows, not one field meaning both.

## Pass 5 — findings: 0

Scope: PB-105 against this design, by reading the change in the six files under `apps/web/lib`, and how the handoff reads initiatives. The sign-off above is for this design's own work and is not repeated.

Only step 6's onward button changes, to "Continue to Sign-Off". The files hold accepted initiatives and count drafts as left out; the card counts queue items, and the queue holds only accepted ones.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
