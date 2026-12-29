# Review — PB-166, a row is reached only through its own engagement

Design: `.agent-rfc/designs/pb-166-child-of-its-engagement.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 1

Scope: by reading only — the code diff, the new tests, and every `session.get` and payload id in the routers.

1. **Python version: the helper used a type parameter list, which needs 3.12.** `ci-python-fastapi.yml`
   runs 3.11, where the module would not import. It is a `TypeVar` now; ruff and a 3.11 parse accept it.

Checked and not a finding: the web app sends its engagement with every actor and method it creates, so the
stricter rule refuses nothing the screens do.

Run after this pass, on real Postgres: 5 of the 6 tests failed on the old code (the sixth covers what must
keep working), all 6 passed on the new, and 29 mutations (10 source, 19 test) each failed at least one.
The local database holds no step or method that already points at another engagement's row.

## Pass 2 — findings: 2

Scope: the whole diff read again (code, tests, docs) against all seven groups, with the full runs.

1. **`docs-match-behaviour`: "all other routers check the engagement" was too strong.** Each one that reads or
   changes a row by its id does. A goal link and a comment's target keep the id they are given, in the
   caller's own engagement, and touch no other row. The design and the archive row say so now.
2. **`docs-match-behaviour`: `docs/review-levers.md` still gave the PB-165 totals.** Both rows updated.

The first start of the API suite was stopped after 22 minutes and about 45 tests: another program had a 6 GB
model loaded in Ollama and the machine was swapping. Nothing from that run is counted.

## Pass 3 — findings: 0

Scope: the final diff, all seven groups.

Declared, not fixed: any consultant can still create or delete a *shared* actor or method, as before.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one lookup for steps and variables, one rule for methods and actors.
Group 2 · Quality / safety            [x] checked — both ids are compared with the address before anything is read out or written.
Group 3 · Architecture / hygiene      [x] checked — no package, table, migration or route; the syntax parses on CI's Python 3.11.
Group 4 · Process                     [x] checked — design first; the tests were run on the old code, from a copy, after the fix was written. Not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; the screens send their own engagement's ids.
Group 6 · Signal integrity            [x] checked — a foreign id and an unknown id give the same answer, compared in the tests.
Group 7 · Auth & session integrity    [x] checked — this closes a way around the membership gate; the gate is untouched.

Tests added:           test_process_model_ownership.py (6)
Mutation-checked:      yes — 29 (10 source, 19 test), on copies of the tree. Each failed at least one test. Baseline green.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-29 and 2026-12-30 on 0415da8 + this change.
                         API     739 passed, 2 skipped (733 and 2 before), three shards; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         red     5 of the 6 new tests fail on 0415da8; the sixth covers what must keep working
                         web     npm test: 301 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 64 passed in 6.6 min
                         production build: NOT RUN, no web file changed
                         burndown: MATCH
                         Not checked by CI.
```
