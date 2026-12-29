# Review — PB-165, two writes at once

Design: `.agent-rfc/designs/pb-165-write-race.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 4

Scope: the code and test diff, every other writer of steps, diagrams and goal rows, and the mutation runs.

1. **`test-that-cannot-fail`: no test told the two lock strengths apart.** With `FOR UPDATE` the suite stayed
   green. Added `test_a_first_visit_does_not_wait_for_a_step_write`, which fails with it.
2. **`test-that-cannot-fail`: no test needed the draft's row lock.** The first tests only covered a row that
   was not stored yet. Added `test_a_draft_keeps_what_is_typed_while_it_is_being_added`; without the lock it
   loses what was typed.
3. **`no-redundant-artifacts`: `populate_existing` in the draft did nothing.** No row object is kept between
   the two reads. The first read now asks for the column only, and the option is gone.
4. **`docs-match-behaviour`: the design said `FOR UPDATE` would always deadlock.** It would make every first
   visit wait, and deadlock only one caught between storing its row and the key check. Corrected.

Checked and not a finding: `ProcessStepRow` is written only in `process_model_router.py`, and all five step
routes take the lock before they read a step. `engagements_router.py` only deletes steps, with the engagement.

## Pass 2 — findings: 2

Scope: the whole diff read again (code, tests, docs) against all seven groups, with the full runs.

1. **`docs-match-behaviour`: the design still said the draft's collision was read, not run.** The new tests
   reproduce it on the old code. Corrected.
2. **`docs-match-behaviour`: `docs/review-levers.md` still gave the PB-164 totals.** Both rows now carry this
   change's runs, with the failure in each.

Two failures looked at, neither from this change:

- API shard 2 of 3: `test_a_custom_stream_accepts_a_second_concept` got 503, "The data service did not
  answer", as it did with PB-164. It is the first test of its shard, while three shards start at once, and it
  uses no changed route. The whole shard passed after a Fuseki restart.
- Browser suite: `ontology-add-concept`, "refused by the rules". The message was found, but 13.5% of it
  stayed outside the visible area for 30 s. No file of that page is in this change. The test then passed
  three times out of three. The cause was not looked for.

## Pass 3 — findings: 0

Scope: the final diff, all seven groups.

Declared, not fixed:

- A step of another engagement can be changed or deleted by its id: PB-166, reproduced.
- Saving a diagram, tagging a step or editing a goal row still overwrites a write that lands between its own
  read and write, as before.
- An engagement deleted between the read and the insert of a goal row still answers 500, as before.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one insert for three callers, one lock helper for five routes; the row id is spelled once.
Group 2 · Quality / safety            [x] checked — values are bound; the conflict is named, so any other constraint still raises.
Group 3 · Architecture / hygiene      [x] checked — no package, table, migration or route; SPECS says step writes take turns.
Group 4 · Process                     [x] checked — design first, tests red first; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed.
Group 6 · Signal integrity            [x] checked — a 200 no longer hides doubled steps; "created" is said only for a row this call stored.
Group 7 · Auth & session integrity    [x] checked — the gates are untouched; the hole found beside them is PB-166.

Tests added:           test_first_visit_race.py (11 more, 17 in all)
Mutation-checked:      yes — 33 (20 source, 13 test), on a copy of the tree. Each failed at least one test. Baseline green.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-29 on fefda49 + this change.
                         API     733 passed, 2 skipped (722 and 2 before), three shards, one run twice; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         race    12 new engagements, two callers at once. Before: loading steps 500 in 12, two added steps in one place in 12,
                                 a step missing from the diagram in 12, adding a function 500 in 12. After: 0 of each.
                         web     npm test: 301 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 63 passed, 1 failed in 7.9 min; the failed one then passed 3 of 3
                         production build: NOT RUN, no web file changed
                         burndown: MATCH
                         Not checked by CI.
```
