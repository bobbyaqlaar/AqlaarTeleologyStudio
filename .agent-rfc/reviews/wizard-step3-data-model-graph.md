# Review — wizard-step3-data-model-graph

Design: `.agent-rfc/designs/wizard-step3-data-model-graph.md`

**Files:** ontology workspace, `technical-details.tsx`, `ontology_router`, `fuseki_client`, streams pages, `test_step3_data_model.py`.

## Pass 1 — findings: 0

- `test-the-contract` — OK. Step 3 tests passed with the step suite: custom stream id accepted, copied vs custom origin, blank ontology TTL only for custom, custom process initializes a blank ontology.
- `intuitive-journey` — OK. Opened `/streams/o2c/ontology` on `eng-66d8348d`. Heading "Data Model · Order to Cash". Footer Back to Current Flow / Continue to Target State. The graph was still loading; the page did not show "Could not load engagement."
- `failure-is-not-a-result` — OK. The blank-ontology test separates a custom process from a missing baseline. This pass did not find a path that reports an empty graph as a loaded template.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] gap — Pass 1 walked one lever, on a screen that never finished loading
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no session change

Tests added:           services/api/tests/test_step3_data_model.py
Mutation-checked:      not run — blank TTL and custom init asserted directly
Fixtures re-pinned:    n/a — no golden eval fixture
Gates run:             pytest steps 1–6: 30 pass. Browser: eng-66d8348d O2C data model.
```

**Group 5, split (2026-12-09, plan S14 / F12).** `[x] checked` said nothing
about which of Group 5's nine levers were exercised. AgentSmith's
`validation-checklist.md` Step 2.4 requires that an unwalked lever and a
satisfied one not read the same way, and names three that this repo's tooling
cannot walk. No pass's finding count is changed by this edit.

- Walked on the rendered screen, Pass 1 `:10` — `intuitive-journey`, and only
  partly. `eng-66d8348d` `/streams/o2c/ontology`: heading "Data Model · Order to
  Cash", the Back to Current Flow / Continue to Target State footer, and no
  "Could not load engagement." But the pass records the graph as **still
  loading** on a loaded-template stream, so the loaded graph was never seen, and
  the custom-origin empty state this slice's design added
  (`.agent-rfc/designs/wizard-step3-data-model-graph.md:46`,
  "Custom process — add business concepts here") was never opened.
- Walked in code and a test, not on a screen, Pass 1 `:11` —
  `failure-is-not-a-result`. The blank-ontology test separates a custom process
  from a missing baseline on the API.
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

The Data Model step's label, address and fallback to step 1 are unchanged in `navigation.ts`; nothing else there belongs to this step.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
