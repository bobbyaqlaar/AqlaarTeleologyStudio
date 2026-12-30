# Review — wizard-step4-target-state

Design: `.agent-rfc/designs/wizard-step4-target-state.md`

**Files:** teleology workspace, `objectives-editor.tsx`, `teleology_router`, step 4 migration, `test_step4_target_state.py`.

## Pass 1 — findings: 0

- `test-the-contract` — OK. Step 4 tests passed with the step suite: custom stream id accepted for teleology, copied streams use `sourceIndustry`, objectives normalize onto goals, custom function row round-trips.
- `intuitive-journey` — OK. Opened `/teleology` on `eng-66d8348d`. Heading "Target State". Chips include Claims Intake. One O2C row, draft, with objectives / gaps / ambitions. Footer Back to Data Model / Continue to Gap Analysis.
- `ambiguous-signals` — OK. The loaded row shows 0 objectives and status Draft. Empty is not shown as a completed target.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 1 walked one lever on the screen; see the Group 5 split below
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no session change

Tests added:           services/api/tests/test_step4_target_state.py
Mutation-checked:      not run — custom function row asserted on the response
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. Browser: eng-66d8348d Target State.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen, Pass 1 `:10` — `intuitive-journey`.
  `eng-66d8348d` `/teleology`: heading "Target State", the Claims Intake chip,
  one draft O2C row with objectives / gaps / ambitions, the Back to Data Model /
  Continue to Gap Analysis footer.
- Walked for the empty case only, Pass 1 `:11` — `failure-is-not-a-result`. The
  loaded row showing 0 objectives at status Draft was checked, and recorded
  under Group 6's `ambiguous-signals`. Unavailable and measured-zero were not
  rendered or compared, so two of that lever's three readings are unwalked.
- Not walked, and not claimed: `irreversible-needs-confirmation`,
  `no-double-submit`, `denied-vs-missing`, `stale-data-is-labelled`.
- Not walkable from this repo's tooling (Step 2.4):
  `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
  `matches-the-existing-component-language` are hand checks here, not gates.
  The trigger that would bring someone back to them is the first gate that
  drives a browser; today none does — `docs/review-levers.md` § Repo gates,
  E2E row.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in the six files under `apps/web/lib`, and how the pack reads this step's rows. The sign-off above is for this design's own work and is not repeated.

The Target State step is unchanged. The pack prints `objectives` first and falls back to `goals`, which agrees with this design's rule that goals are projected from objectives.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
