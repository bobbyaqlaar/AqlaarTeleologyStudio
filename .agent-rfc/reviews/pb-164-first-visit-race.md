# Review — PB-164, two first visits at once

Design: `.agent-rfc/designs/pb-164-first-visit-race.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 3

Scope: the code and test diff, every GET that writes, every other insert into the two tables, and the
mutation runs.

1. **`declared-vs-enforced`: nothing pinned the order the goal rows go in.** The design says the order
   stops two requests from waiting for each other, and no test failed without it. Added
   `test_two_first_visits_to_the_goals_never_wait_for_each_other`; reversing the order now fails it.
2. **`backlog-discipline`: PB-165 named a route that cannot collide.** `seed-from-process` answers 404 when
   no diagram is stored, so it never inserts one. The row now names the helper that does,
   `_persist_generated_bpmn`, which adding a step calls too.
3. **`no-redundant-artifacts`: a drafted test altered a shared table and asserted nothing.** Removed before
   it ran.

Checked and not a finding: the sign-in upserts, the PDF export's audit row (random id), the connectors
seed (PB-076) and the ontology fill (a PUT of the same file) do not fail when two arrive at once. A row id
cannot belong to another engagement.

## Pass 2 — findings: 1

Scope: the whole diff read again (code, test, docs) against all seven groups, with the full runs.

1. **`docs-match-behaviour`: `docs/review-levers.md` still gave the PB-156 totals.** Both rows now carry
   this change's runs, with the failure in each.

Two failures looked at, neither from this change:

- API shard 2 of 3: `test_a_custom_stream_accepts_a_second_concept` got 503, "The data service did not
  answer" (a read timeout to Fuseki, up 8 hours). That test uses neither changed route. The whole shard
  passed after a Fuseki restart.
- Browser suite: `ask-show-and-tell`, the first test, waited 30 s for a button on Target State, which reads
  a changed route. So it was run three times more: passed each time, in 15 to 17 s against 1.8 min. Its
  trace was not kept, so a slow cold compile is the likely cause, not a proven one. Two other starts of the
  suite timed out before any test, waiting 120 s for the web servers.

## Pass 3 — findings: 0

Scope: the final diff, all seven groups.

Declared, not fixed:

- Three writes with the same shape: PB-165.
- An engagement deleted between the read and the insert still answers 500, as before.
- The browser measurement with two windows (3 of 6 failed) was not repeated. The same reads were measured
  through the API instead, by two callers at once.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the Postgres insert membership.py already uses; no wrapper for two calls.
Group 2 · Quality / safety            [x] checked — values are bound; the conflict is named, so any other constraint still raises.
Group 3 · Architecture / hygiene      [x] checked — no package, table, migration or route; SPECS names the first visit as a writer.
Group 4 · Process                     [x] checked — design first, tests red first; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; the false "Couldn't load this workspace" is gone.
Group 6 · Signal integrity            [x] checked — the test proves the request is waiting before the first insert commits.
Group 7 · Auth & session integrity    [x] checked — the membership gate on both routers is untouched.

Tests added:           test_first_visit_race.py (6)
Mutation-checked:      yes — 18 (8 source, 10 test). Each failed at least one test. Baseline green, sha256 restored.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-29 on 9a986b8 + this change.
                         API     722 passed, 2 skipped (716 and 2 before), three shards, one run twice; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         race    30 new engagements, two callers at once: 59 of 60 pairs had a 500 before, 0 after
                         web     npm test: 301 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 63 passed, 1 failed in 15.4 min; the failed one then passed 3 of 3
                         production build: NOT RUN, no web file changed
                         burndown: MATCH
                         Not checked by CI.
```
