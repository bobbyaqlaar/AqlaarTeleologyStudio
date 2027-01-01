# Review — PB-108, a client's applications

Design: `.agent-rfc/designs/pb-108-application-inventory.md`. Levers: `docs/review-levers.md`. Three slices, one commit
each: applications (A), initiatives (B), platforms (C). This record grows with each.

# Slice A — applications

Red first, on `12d7173` with only the new tests: 44 of 44 failed. The Next.js 16.2.9 guide read for the new page:
`01-app/03-api-reference/03-file-conventions/page.md`.

**Where the build went further than the approved design**, each recorded in it: `newApplication` takes `primary`, so the
workshop can replace the main application with a new one in one write; a date before 1950 is refused; a step of any type
counts as a use, not only a plain task. The invariants I2 and I6 now say what the tests do: each of the four writers is
tried as the second one behind a tag, not every pair, and the check of a deleted engagement is in `test_inventory.py`.

## Pass 1 — findings: 6

Scope: running — the API tests, the first full API run, the screens in a browser, and a read of the whole diff.

1. **`validate-on-the-receiving-side`: half of a surrogate pair in a name was a 500.** JSON allows it, FastAPI's refusal
   quotes it, and it cannot be written as UTF-8. Every route had this. `main.py` now writes that answer in ASCII.
2. **`out-of-order-and-repeated`: one application twice on a step.** A step that undo brought back keeps the tag of a removed
   vendor. Typing that vendor's name gave the same id again. Red first, then fixed in `process_router.py`.
3. **`failure-mode-visibility`: a 404 while tagging said "this person is no longer on the engagement".** The shared
   sentence was written for people. Tagging has its own now (`tagFailure`).
4. **`denied-vs-missing`: someone taken off the engagement kept seeing the list.** Every failed read was treated as one
   that passes. A refused read now replaces the list.
5. **`intuitive-journey`: "Another application…" was below 17 suggestions.** A client's own application is the usual reason to
   open the menu. It now follows the client's applications.
6. **`docs-match-behaviour`: the schedule panel still said "system tags".** Changed.

The route sweep of `test_route_handlers.py` failed in the first full run: it compared `{app_id:path}` with OpenAPI's
`{app_id}`. It now reads the path the way OpenAPI writes it; it compares the same set.

## Pass 2 — findings: 6

Scope: every new assertion, by planting a defect in the source and naming the test that must fail.

1. **`test-that-cannot-fail`: the lock of the AI map edit was not proven.** The test renamed a step, which writes no tag.
   It now removes one.
2. **`test-that-cannot-fail`: the fresh read after the lock was not proven.** Python had already dropped the older copy. A
   test now holds it.
3. **`test-that-cannot-fail`: a suggestion under a taken name, or a taken id, was not told apart.** Two cases now.
4. **`test-that-cannot-fail`: the slice Reality takes its scores from was not read for names.** It is now.
5. **`test-that-cannot-fail`: in the browser the stakeholder was not on the engagement**, so an old list stayed on screen and
   the test passed. They are on it now, and their own read must answer 200.
6. **`no-redundant-artifacts`: the check for surrogates in a name did nothing.** Pydantic refuses them first. Taken out.

## Pass 3 — findings: 4

Scope: the browser journeys, by planting nine defects in the screens; pictures at 375 and 1280 pixels, dark and light,
with the longest names; the keyboard alone; and a second read of the whole diff.

1. **`test-that-cannot-fail`: the workshop's own read of the list after a tag was not proven.** One of the nine defects
   survived: no journey added a new application from the workshop. One does now, and expects its name on screen at once.
2. **`gate-integrity`: a wait in the new browser test had no limit of its own.** With the defect it is there to catch, it took
   the whole 300 seconds of the test. It has a budget from `budgets.ts` now.
3. **`matches-the-existing-component-language`: "Another application…" stood four pixels left of the other choices.** It
   was the one choice outside a group.
4. **`docs-match-behaviour`: a comment said "first and last day" above a constant that is the first day only.** Corrected.

## Pass 4 — findings: 1

Scope: every suite on the finished code.

1. **`environment-parity`: a browser test of step 7 depended on what loads first.** `handoff.spec.ts` ("a download that
   fails…") failed once in 71. The step bar loads by itself and moves the page down 48 pixels. When that falls between
   the click and the check, 2 of the message's 16 pixels are under the footer. Older than this change (PB-105), and no file
   of that screen is in it. Held back until the click, the bar makes the old test fail 2 of 2 with the same reading, 0.875.
   The test waits for the bar now; its assertion is as strict as before.

## Pass 5 — findings: 0

Scope: the final code read whole once more, the documents, the siblings, and what the last runs showed.

- `grep-for-siblings`: no use of the old vendor list, its ids or its panel is left; all four writers of step tags take the
  lock; every reader of `systems` gets names, except the two writers that store ids.
- Planted defects, all told: about 70 in the API, 39 in the web part's logic, 9 in the screens, sources equal by sha256
  before and after. All caught, except one that changes nothing: the router's own membership gate, which `ActorDep`
  applies too. The engagement filters in `tag_step` back each other up.
- One whole browser run lost `consultant-flow`. Read in its trace: every request that uses Fuseki took 20 to 35 s, those
  that use Postgres, the new list included, 27 to 48 ms. Run again alone it passed, then failed when the Docker VM ran out
  of memory and stopped Fuseki (`OOMKilled=true`). This is PB-130. With Fuseki started fresh, the whole suite passed on
  the same sources, by one digest over all tracked files of the web app and the API.
- Not changed, and known. The step bar moves the page down when it arrives, on every page of the journey (pass 4). A tag on
  a deleted step that undo brings back reads "Removed application". A step tag longer than 1,000 bytes gets no entry in
  the migration. In one early run the Next.js development overlay showed "1 Issue" on the new page; it did not come back
  in later runs with a listener on the console, and was not explained. PB-158: the PDF export's other text.

## Sign-off

Slice A.

```
Group 1 · DRY & shared code           [x] checked — one vendor list instead of two; one picker, one removal dialog, one function that turns ids into names.
Group 2 · Quality / safety            [x] checked — names are one line and bounded, escaped in the PDF, shown as text; an owner goes to no model, file or audit entry.
Group 3 · Architecture / hygiene      [x] checked — no package; one table, one router; database work stays off the event loop; the process row is locked before the application.
Group 4 · Process                     [x] checked — design approved first and amended where the build went further, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — 375 and 1280 pixels, dark and light, keyboard alone; removal asks first and says what is in use.
Group 6 · Signal integrity            [x] checked — not known, none, unavailable, refused and removed each have their own words; approximate is never shown as exact.
Group 7 · Auth & session integrity    [x] checked — every route by role and reason; a stakeholder adds only through a step they may edit; another engagement's id finds nothing.

Tests added:           test_inventory.py (49), inventory.test.ts, write-failure.test.ts (+1), inventory.spec.ts (2)
Mutation-checked:      yes — see passes 2, 3 and 5.
Fixtures re-pinned:    KG fixture rebuilt with the change staged; vendor list of 12d7173 kept as a fixture.
KG query:              kg:91e7163702ca (the changed files read whole, the others where they use a changed name)
Gates run:             2027-01-01 on 12d7173 + this change.
                         API     three shards: 926 passed, 2 skipped, in 7.5 min
                         ruff    0.15.20, check and format: clean
                         web     npm test: 331 passed   tsc --noEmit: 0   lint: 14 errors, 7 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 71 passed in 6.2 min; two whole runs before it had 1 failure each, see passes 4 and 5
                         production build and its suite: 10 passed, before pass 4 changed one browser test
                         burndown: MATCH
                         Not checked by CI.
```

## Pass 6 — findings: 1

Scope: CI on `8ebd28a`, 2027-01-02. AgentSmith gates and CI: Web passed; CI: Python/FastAPI failed: 4 failed, 922 passed.

1. **`environment-parity`: four of the new tests passed only in the shards.** `test_connector_write_gate.py` and others load
   the API modules again. `test_inventory.py` had imported the routers at the top of the file, so it replaced the model and
   the connector in copies the app no longer ran. CI runs every file in one process; the three shards never had such a
   file before this one. Reproduced here with two files: the same 4 failed. The routers are looked up when a test runs
   now. No assertion and no product code changed.

## Pass 7 — findings: 0

Scope: the repaired test file, and its siblings.

- It passes after `test_connector_write_gate.py` (65 passed) and alone (49 passed).
- `grep-for-siblings`: no other place in the file replaces something in a router imported at the top.

## Sign-off

The repair after slice A.

```
Group 1 · DRY & shared code           [x] checked — one helper still replaces the model for both routers.
Group 2 · Quality / safety            [x] checked — n/a, no product code changed.
Group 3 · Architecture / hygiene      [x] checked — no package; three imports moved into the tests that need them.
Group 4 · Process                     [x] checked — reproduced red first, in the order CI uses.
Group 5 · Intuitive UI                [x] checked — n/a, no screen changed.
Group 6 · Signal integrity            [x] checked — the gate notes say what three shards cannot show.
Group 7 · Auth & session integrity    [x] checked — n/a, no request or role check changed.

Tests added:           none; 4 repaired in test_inventory.py
Mutation-checked:      no new assertion. The 4 tests failed when the replacement did not reach the app, and pass now.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:dd8556a46334 (5 files listed; the changed ones read)
Gates run:             2027-01-02 on 8ebd28a + this change.
                         API     one process, as CI runs it: 926 passed, 2 skipped, in 8.8 min
                         ruff    0.15.20, check and format: clean
                         web, e2e, production build: not run, no file of theirs changed
                         burndown: MATCH
```
