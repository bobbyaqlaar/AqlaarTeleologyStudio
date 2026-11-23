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
Group 5 · Intuitive UI                [x] checked — Pass 4. New heuristic sentences use the client label. Accept sits inside the scrolling main, clear of the footer.
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer, or session change

Tests added:           services/api/tests/test_step6_initiatives.py (7), apps/web/lib/initiatives-step6.test.ts
Mutation-checked:      not run — 409, custom stream, and bad-stream drop asserted directly
Fixtures re-pinned:    n/a — no pinned eval fixture
Gates run:             npm test 112 pass; pytest test_step6_initiatives.py plus steps 1–5: 30 pass. Browser 2026-11-23 on eng-66d8348d after the shell and label fixes.
```

## Pass 4 — findings: 0

- `one-catalog` — OK. The heuristic sentence uses the engagement's `value_streams_config` label. The id stays on `streams`. A new draft on `eng-66d8348d` reads "Claims Intake 10/100". The accepted row kept the sentence stored before this fix; draft replacement does not rewrite accepted rows.
- `keyboard-and-screen-reader-operable` — OK. `AppShell` is `h-dvh` and `main` is the scrollport (`min-h-0 flex-1 overflow-auto`). Footer top meets main bottom. Accept, scrolled into view, is inside main (bottom 377, footer 540) and is not covered.
- `test-the-contract` — OK. The unit test asserts the label is in the narrative and the raw id is not. The draft integration test asserts the same on the response. `initiatives-step6.test.ts` asserts the shell scroll classes. Web suite: 112 pass. Step API tests: 30 pass.
- `ambiguous-signals` — OK. An accepted row's old sentence is history. A new draft is the label. Those are different rows, not one field meaning both.
