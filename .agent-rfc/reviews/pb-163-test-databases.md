# Review — PB-163, the test suites write to databases of their own

Design: `.agent-rfc/designs/pb-163-test-databases.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 6

Scope: the whole diff, and what the unit and mutation runs showed.

1. **`when-the-fallback-fails`: a child run that timed out was no longer stopped.** Moving
   `test_fresh_database` from `subprocess.run` to `Popen`, to learn its process id, lost that. It is
   killed in a `finally`.
2. **`no-copy-paste`: a test helper listed the databases again** beside `own_database.names()`. Removed.
3. **`declared-vs-enforced`: two guards had no test**, a config naming the app's own database, and
   the blank URL when a credential is missing. Added; both mutants fail.
4. **`one-catalog`: the teardown carried its own wait length.** `budgets.test.ts` caught it. It is `API_WRITE`.
5. **`out-of-order-and-repeated`: the recreate test used a finished process's id**, so another shard
   ending at that moment would drop its database mid-test. It uses a live process.
6. **`docs-match-behaviour`: the design said eight modules make their own database.** Ten do.

## Pass 2 — findings: 0

Scope: the whole final diff, code, tests and docs, all seven groups, after the full runs.

Declared, not fixed:

- Ten API test modules still make databases with random names; a killed run leaves them, and 14
  old ones are on the owner's server.
- PB-162's four queries for each engagement remain.
- A demo recorded through the browser suite no longer stays in `ots` afterwards.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one helper makes and drops; one liveness rule for both stores.
Group 2 · Quality / safety            [x] checked — the name guard is in the function that drops; `ots` is refused.
Group 3 · Architecture / hygiene      [x] checked — no package; one optional variable, documented.
Group 4 · Process                     [x] checked — design first, red first; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed.
Group 6 · Signal integrity            [x] checked — not created, not removed and no credential are separate warnings.
Group 7 · Auth & session integrity    [x] checked — no auth change; no credential in config or code.

Tests added:           test_own_database.py (12); test_fresh_database.py, test_credentials_from_env.py and endpoints.test.ts extended.
Mutation-checked:      yes — 23; all fail. Two were first judged against a copy whose baseline was red, and were run again
                       in the tree: baseline green, both fail, sha256 restored.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-28 on 1ab3479 + this change.
                         API     683 passed, 2 skipped, three shards; then 2 tests added and 2 test files edited, and those
                                 files with four neighbours run again: 60 passed, 1 skipped. "LIVE OLLAMA TEST: NOT RUN"
                         web     npm test: 299 passed
                         tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 192 files already formatted
                         e2e     --workers=1, both projects: 60 passed in 8.0 min, Fuseki restarted first
                         `ots` before and after every run: 45 engagements, 20,959 audit events, 6 people. No test database left.
                         With another program on :8000 the browser suite stops and names the address.
                         Not run: production build, ingest (nothing they read changed). Not checked by CI.
```

## Pass 3 — findings: 0

Scope: PB-105 against this design, by reading the change in `test_handoff.py`. The sign-off above is for this design's own work and is not repeated.

It imports `main` and `db` inside its fixture and helpers, after `conftest.py` has set the test database, and names no database itself.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
