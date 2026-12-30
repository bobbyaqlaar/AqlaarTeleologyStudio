# Review — PB-157, the demo users keep their ids

Design: `.agent-rfc/designs/pb-157-fixed-user-ids.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 1

Scope: by reading — the realm file, the new test, the two guides, all seven groups. The measurement on a real
Keycloak and the API suite were still running or to run.

1. **`docs-match-behaviour`: someone else's container.** The pinned ids are those of the owner's container. On
   any other machine the ids change one last time, when its container is recreated. `docs/OPERATIONS.md` says so.

Run after this pass, on throwaway Keycloak 26.0 containers (the project's own was not touched): from the old file
a new container gave alex `b09d0070…` and jordan `ef9b30d8…`, neither the id in use; from the new file two
containers each gave the two ids in the file, with the same roles and audience. Two earlier starts timed out on
a busy Mac and are not counted.

## Pass 2 — findings: 1

Scope: the whole diff against all seven groups, with the full runs.

1. **`docs-match-behaviour`: `docs/review-levers.md` still gave the PB-166 totals.** Both rows updated, with
   what a busy Mac does to the API suite.

The API suite failed twice before it passed, and the cause was looked for: 18 and then 16 failures and errors,
all "The data service did not answer". In the second run 38 of 1,920 Fuseki requests took over 5 s, the longest
66 s, while macOS was scanning storage; idle, Fuseki answers in 10 ms. The shards run one after another, with
that scan closed for most of the run, passed whole. None of the failed tests reads the realm file.

## Pass 3 — findings: 0

Scope: the final diff, all seven groups.

Declared, not fixed: a person added only in the Keycloak admin console is lost with the container; the plaintext
demo passwords stay PB-121.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the ids are in the realm file; the test repeats them on purpose, to pin them.
Group 2 · Quality / safety            [x] checked — a user id is not a secret; no credential added or moved.
Group 3 · Architecture / hygiene      [x] checked — no package, volume, table, migration or route.
Group 4 · Process                     [x] checked — design first, test red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed.
Group 6 · Signal integrity            [x] checked — the failure names the file and says what changing an id breaks.
Group 7 · Auth & session integrity    [x] checked — same roles and audience in the token; the sign-in tests pass on the existing container.

Tests added:           test_realm_user_ids.py (1)
Mutation-checked:      yes — 8 changes to the file or the ids (missing, changed, swapped, shared, user added or removed). Each failed the test. Baseline green.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-30 on ab1e20c + this change.
                         API     740 passed, 2 skipped (739 and 2 before), third run, shards one after another; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         web     npm test: 301 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 64 passed in 11.2 min
                         production build: NOT RUN, no web file changed
                         burndown: MATCH
                         Not checked by CI.
```
