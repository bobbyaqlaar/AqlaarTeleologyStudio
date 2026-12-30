# Review — pb-060-progress-scope

Design: `.agent-rfc/designs/pb-060-progress-scope.md`

**Files:** `services/api/stream_scope.py`, `services/api/tests/test_stream_scope.py`, `services/api/engagements_router.py`, `apps/web/lib/scope/step-complete-label.ts`, `apps/web/lib/scope/step-complete-label.test.ts`, `apps/web/components/shell/engagement-stepper.tsx`

## Pass 1 — findings: 0

- `aggregates-name-their-scope` — OK. `all_streams_covered({"o2c", "p2p"}, {"o2c"})` is false. Both streams covered is true. An empty required set is false. Progress uses that for tags and teleology against the enabled loaded streams, and for ontology against the non-custom ones. Gap Analysis still needs Target State plus Current Flow or Data Model, so it inherits the same scope.
- A complete Current Flow, Data Model, Target State, or Gap Analysis step is labelled "complete for every loaded stream in scope". Scope and an incomplete step do not get that label.
- Initiatives still complete when any initiative exists. That was not this row.

The stepper was not clicked. Port 3001 was not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one covered-set function
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-060 archived
Group 5 · Intuitive UI                [x] checked — the check names every loaded stream
Group 6 · Signal integrity            [x] checked — one stream is not the whole set; empty is not complete
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `pytest services/api/tests/test_stream_scope.py` (6 passed). `cd apps/web && npm test` (137 passed). `ruff check` on the scope module, its test, and the engagements router passed. GitHub has not run this main.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `stream_scope.py` and `get_progress`. The sign-off above is for this design's own work and is not repeated.

`all_streams_covered` is unchanged: an empty set is still not complete. `loaded_in_scope` returns what the two list comprehensions it replaces returned, in the same order, so every tick and `firstLoadedStream` keep their meaning.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
