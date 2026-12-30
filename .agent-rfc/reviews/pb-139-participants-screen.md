# Review — pb-139-participants-screen

Design: `.agent-rfc/designs/pb-139-participants-screen.md`

**Files:** `db_models.py`, one migration, `membership.py`, `audit.py`, `engagements_router.py`,
`comments_router.py`, `process_model_router.py`, `export_router.py`, one new API test file and
seven changed; the People page, its three components, `lib/people/`, `lib/auth/`, the role
context, the shell and engagement-list components it touches, the service, types; browser specs;
docs, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

- **Red first.** Browser: *Approve* answered "Engagement not found", and no "Open people" link
  existed. API: 29 of the 31 new tests failed on the old code.
- **Mutations: 78**, all fail a named test from a green baseline, sha256 checked: API 38 in
  private copies, browser 30 and unit 10 in place. Two browser mutants survived at first (Pass 2).
- **Seen** at 390 and 1280 px: list, add, remove, settings.
- **Under real sign-in:** Alex finds Jordan by username and adds them; Jordan's 404 becomes 200,
  without controls. Approving in and out of scope is tested with demo identities only.
- **Next guide read** (next@16.2.9): `01-app/03-api-reference/04-functions/use-router.md`.
- **Not measured:** CI, which starts no job (billing); a real screen reader.

## Pass 1 — findings: 5

Scope: the three People components and the shell, before mutating them.

1. **`stale-data-is-labelled`: the list stayed as it was opened.** A consultant demoted meanwhile
   kept every control. It rereads when the window regains focus.
2. **`denied-vs-missing`: a consultant demoted before searching read "Couldn't load people".** The
   failed search now checks the record and says what happened.
3. **`ambiguous-signals`: "Not saved" could be false.** If the reply to stepping down was lost, the
   change was stored. The message now states only the present role.
4. **`failure-is-not-a-result`: two messages named a cause the screen cannot know** ("Someone else
   removed them"). They state the fact.
5. **`test-that-cannot-fail`: search by username, leaving, whose list is shown, and a person removed
   by someone else had no test.** Added.

## Pass 2 — findings: 4

Scope: the API diff, and what the mutation and browser runs showed.

1. **`test-that-cannot-fail`: the scope test left the engagement**, which remounts everything, so it
   passed without the reread on navigation. It now moves between two of its pages.
2. **`test-that-cannot-fail`: the width test measured the page, not the rows.** It measures both.
3. **`fixture-truth`: two tests depended on the size of this machine's database.** The demo
   consultant's list is 2,713 engagements, 10,853 queries, 8 s or more; this change adds one query.
   The tests now answer the list with one engagement. The queries are PB-162.
4. **`out-of-order-and-repeated`: the 1280 px test measured before the people had loaded.** It waits.

## Pass 3 — findings: 0

Scope: the whole diff after those fixes, code, tests and docs, all seven groups.

Declared, not fixed:

- PB-157 to PB-162, found here.
- The API cannot see a role changed in Keycloak until that person signs in again.
- Administrators cannot be added to an engagement or create one (PB-080).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one role rule in the API, one mirror on screen, same table of cases in both tests.
Group 2 · Quality / safety            [x] checked — row lock, re-check under it, `expected`; every rule is in the API.
Group 3 · Architecture / hygiene      [x] checked — no package; one additive table; specs, manual and test script updated.
Group 4 · Process                     [x] checked — design first; owner decided four questions; not pushed.
Group 5 · Intuitive UI                [x] checked — asks before removing, keyboard path, both widths, app's own components.
Group 6 · Signal integrity            [x] checked — saved, refused, not on it, and unavailable read differently.
Group 7 · Auth & session integrity    [x] checked — demo headers cannot rewrite a person a token proved; the record never raises a role.

Tests added:           test_participants.py (32), engagement-role.test.ts (2), write-failure.test.ts (2), people.spec.ts (12), sso-required.spec.ts (+1)
Mutation-checked:      yes — 78; all fail.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-28 on 8faf320 + this change.
                         API     673 passed, 2 skipped (641 and 2 before), three shards; "LIVE OLLAMA TEST: NOT RUN"
                         web     npm test: 299 passed (295 before)
                         ingest  18 passed
                         tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         production build: ok, with test:e2e:production 10 passed
                         ruff 0.15.20  check: All checks passed!   format --check: 198 files already formatted
                         e2e     --workers=1, both projects: 59 passed, 1 failed in 13.4 min (47 before), Fuseki restarted first.
                                 The failure was the run's first test: its page took 18.6 s to compile and opened about 2 s
                                 past the 30 s wait. Run again, it passed. No budget was raised.
                         Not checked by CI.
```

## Pass 4 — findings: 0

Scope: PB-105 against this design, by reading the change in the five files. The sign-off above is for this design's own work and is not repeated.

The participant writes and their row lock are untouched. The new spec adds its stakeholder through `addParticipant`, and the pack is refused to anyone not on the engagement. `people.spec.ts` still opens `/review` and is redirected.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean; `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
