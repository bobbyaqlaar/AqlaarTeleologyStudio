# Review — wizard-step5-gap-analysis

Design: `.agent-rfc/designs/wizard-step5-gap-analysis.md`

**Files:** alignment and reality workspaces, `stream-chip-bar.tsx`, `alignment_router`, `reality_router`, `gaps_router`, `lib/alignment/gap-priority.ts`, `test_step5_gap_analysis.py`.

## Pass 1 — findings: 0

- `test-the-contract` — OK. Step 5 tests passed with the step suite: custom stream id accepted, reality baseline industry and objectives projection, alignment report includes the custom stream.
- `intuitive-journey` — OK. Opened `/alignment` on `eng-66d8348d`. Heading "Gap Analysis". Copy says lowest scores first. Chips include Claims Intake. Footer Back to Target State / Continue to Initiatives.
- `ambiguous-signals` — OK for this slice's own rows. A C2M row shows score 10 with 0 objectives and 0 steps. That score is PB-074, still open. This slice does not claim to change the scorer, and this pass does not treat 10 as "measured, all good."
- `when-the-fallback-fails` — OK. `LlmUnavailable` on gap suggestions keeps the heuristic list and is marked fail-open. The handler does not report an empty success.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 1 walked one lever on the screen; see the Group 5 split below
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no session change

Tests added:           services/api/tests/test_step5_gap_analysis.py
Mutation-checked:      not run — custom stream asserted on the alignment report
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. Browser: eng-66d8348d Gap Analysis.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen, Pass 1 `:10` — `intuitive-journey`.
  `eng-66d8348d` `/alignment`: heading "Gap Analysis", lowest-scores-first copy,
  the Claims Intake chip, the Back to Target State / Continue to Initiatives
  footer.
- Walked in the handler, not on a screen, Pass 1 `:12` —
  `failure-is-not-a-result`. `LlmUnavailable` on gap suggestions keeps the
  heuristic list and is marked fail-open; recorded under Group 2's
  `when-the-fallback-fails`. Empty, unavailable and zero were not compared as
  three renderings on the screen.
- Not walked, and not claimed: `irreversible-needs-confirmation`,
  `no-double-submit`, `denied-vs-missing`, `stale-data-is-labelled`.
- Not walkable from this repo's tooling (Step 2.4):
  `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
  `matches-the-existing-component-language` are hand checks here, not gates.
  The trigger that would bring someone back to them is the first gate that
  drives a browser; today none does — `docs/review-levers.md` § Repo gates,
  E2E row.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in the six files under `apps/web/lib`. The sign-off above is for this design's own work and is not repeated.

The Gap Analysis step is unchanged. The pack's gaps are those stored on approved target-state rows; it prints no alignment score.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
