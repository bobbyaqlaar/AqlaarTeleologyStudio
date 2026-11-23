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
Group 5 · Intuitive UI                [x] checked
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — consultant gate unchanged

Tests added:           services/api/tests/test_step2_current_flow.py
Mutation-checked:      not run — bad stream id asserted as 400
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. Browser: eng-66d8348d O2C process.
```
