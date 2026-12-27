# Review — sample-client-zenith-tech

Design: `.agent-rfc/designs/sample-client-zenith-tech.md`

**Files:** `services/api/db.py`, the three web mock stores,
`create-engagement-dialog.tsx`, README, SPECS, UserManual, manual-test-script,
backlog row PB-145, the knowledge-graph fixture. All in scope.

## Measurements

**The seed, run on an empty SQLite file, twice:** 2 engagements (`eng-zenith-001`
Zenith Tech, `eng-globex-002`), 10 streams, 1 comment, 3 target-state rows; the
second run added nothing; no row holds "acme". The Postgres on this machine
already has engagements, so the seed does not run there.

## Pass 1 — findings: 1

1. **`docs-match-behaviour`: the examples are wrong on an older database.** The
   seed rewrites nothing, so a database that holds the Acme sample answers 404 to
   the new id. The README now says which id such a database has.

Checked and left, as the design says: dated history, tests with their own
"Acme" client, and `DEFAULT_INSTANCE_URLS`, which are hosts the API calls.

## Pass 2 — findings: 0

Scope: the whole diff again, with the README sentence. The API seed and the web
mock hold the same id and client. No spec looks up the placeholder. No
credential, no endpoint, no wait length changed.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — literals renamed in place; the seed and its web mirror agree.
Group 2 · Quality / safety            [x] checked — no logic changed; both seed guards read the new id.
Group 3 · Architecture / hygiene      [x] checked — no package, no new file but this record and its design.
Group 4 · Process                     [x] checked — owner's request quoted in the design; design first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — one placeholder's text. Read in code, not on screen.
Group 6 · Signal integrity            [x] checked — no signal changed.
Group 7 · Auth & session integrity    [x] checked — participants of the sample are unchanged.

Tests added:           none; a rename of sample data. The seed was run and its rows read (above).
Mutation-checked:      n/a — no new assertion.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on 2ec1310 + this change.
                         API  all 59 files, three disjoint groups: 175 + 216 + 163 = 554 passed, 1 skipped; "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 276 passed
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         kg check: green after the rebuild
                         Not run: e2e (no spec reads the sample or the placeholder); CI (nothing was pushed).
```
