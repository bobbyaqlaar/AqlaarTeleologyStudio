# Review — wizard-step2-current-flow

Design: `.agent-rfc/designs/wizard-step2-current-flow.md`

**Files:** process workspaces, BPMN panels, `process_router`, `process_model_router`, `lib/process/current-flow-model.ts`, `test_step2_current_flow.py`.

## Pass 1 — findings: 0

- `test-the-contract` — OK. Step 2 tests passed with the step suite (30 pass): copied source industry wins, engagement custom functions are allowed actor units, `validate_stream_or_custom` rejects a bad id, custom process plus custom function actor round-trips.
- `validate-on-the-receiving-side` — OK. The bad stream id is a 400 from the API test, not a client-only check.
- `failure-is-not-a-result` — OK. The design's blank custom BPMN does not fall back to baseline tasks. The unit test covers custom process seeding; this pass did not find a second fallback.
- `intuitive-journey` — OK. Opened `/streams/o2c/process` on `eng-66d8348d`. Heading "Current Flow · Order to Cash". Process chips include "Claims Intake Custom". Footer is Back to Scope / Continue to Data Model. The model was still loading; no error screen.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 1 walked one lever on the screen; see the Group 5 split below
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — consultant gate unchanged

Tests added:           services/api/tests/test_step2_current_flow.py
Mutation-checked:      not run — bad stream id asserted as 400
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. Browser: eng-66d8348d O2C process.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen, Pass 1 `:12` — `intuitive-journey`.
  `eng-66d8348d` `/streams/o2c/process`: heading "Current Flow · Order to Cash",
  the Claims Intake Custom chip, the Back to Scope / Continue to Data Model
  footer. The pass itself records that the model was **still loading**, so the
  loaded screen was never seen.
- Walked in code and a test, not on a screen, Pass 1 `:11` —
  `failure-is-not-a-result`. A blank custom BPMN does not fall back to baseline
  tasks; asserted on the API, not observed as three renderings on a screen.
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

The Current Flow helpers are unchanged. PB-105 calls `resolveStreamDisplay` rather than writing a second label rule.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
