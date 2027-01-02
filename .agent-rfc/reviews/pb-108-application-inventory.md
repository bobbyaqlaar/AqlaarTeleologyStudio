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

# Slice B — what an initiative replaces or changes

Built on `86d4d6c`. Red first, with only the new tests: 27 failed and 86 passed in the three files. Nothing in the
approved design had to change. Two details it left open are written into it: a suggested vendor is added when the
initiative is saved, as on a step, and the form asks "Replaces" or "Changes" instead of assuming one.

## Pass 8 — findings: 3

Scope: by reading — the whole diff, against the levers, and the files `kg impact` lists that use a changed name.

1. **`test-the-contract`: an application sent in an edit without a note made both downloads a 500.** An edit keeps only
   the fields that were sent, also inside the list, so the row had no `note`, and `handoff_router.py` reads it. The
   screen always sends one, so only another client would meet this. The test sent it too. Red in two tests, then fixed
   where the row is written.
2. **`matches-the-existing-component-language`: the picker's name field was a form, and a form cannot stand in the
   initiative form.** Enter would have saved the initiative. It is a group now; Enter still adds, here and on a step.
3. **`docs-match-behaviour`: two sentences on the Applications screen spoke of steps only.** Both name initiatives now.

## Pass 9 — findings: 2

Scope: every new assertion, by planting 33 defects in the API, 12 in the web part's logic and 7 in the screens.

1. **`test-that-cannot-fail`: initiatives of another engagement could have been counted.** A typed application has a random
   id, so only a vendor's id is the same in two engagements. The test uses one now.
2. **`gate-integrity`: a click in a new browser test had no limit of its own.** With its defect planted it took the whole
   300 seconds of the test. It waits for the button first, with the usual limit.

All 52 are caught, sources equal by sha256 before and after.

## Pass 10 — findings: 2

Scope: pictures of the card, the detail and the form at 375 and 1280 pixels, light and dark, with a name of 118
characters and a note of 500; the keyboard alone; the browser console (no error); the document pack as a page.

1. **`works-at-real-viewport-sizes`: a long name pushed the page sideways on a phone, and on a desktop the form under the
   detail, where "Add application…" could not be clicked.** The grid and the form grew to the longest word. Red first
   (722 pixels on a 375 pixel screen), then fixed in both places; each fix is proven by itself.
2. **`keyboard-and-screen-reader-operable`: after an application was added or taken off, the focus was lost.** It goes to
   "Replaces" of the one just added, and stays in the section after a removal. Red first in two tests.

## Pass 11 — findings: 0

Scope: the whole diff read once more after the last repair, and the four suites on that code (digest `76440ce4`, the same
before the first and after the last).

- Every suite passed on the first try. The whole API suite ran in one process, so the files that load the API modules
  again ran before this slice's tests, as on CI.
- The note repair of pass 8 is covered in the repository itself by that run.
- Known and left: a name typed in the picker and not added is protected on Save, not on the other ways out of the form;
  an engagement deleted while an initiative is being created can still answer 500, as before this slice.

## Sign-off

Slice B.

```
Group 1 · DRY & shared code           [x] checked — the picker, the inventory hook, the name lookup and the tag rule of slice A are used again; "Replaces" and "Changes" are named once on each side.
Group 2 · Quality / safety            [x] checked — a note is one line and at most 500 characters, escaped in the PDF, shown as text; no application or note goes to a model with a draft.
Group 3 · Architecture / hygiene      [x] checked — no package; one column; the initiative is locked before the application, a removal takes only the application.
Group 4 · Process                     [x] checked — approved design, two details added, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — 375 and 1280 pixels, dark and light, keyboard alone, a 118-character name; replaces or changes is asked, not assumed.
Group 6 · Signal integrity            [x] checked — a list that cannot be read says so and keeps the stored names; a refused removal lists what names it and says what to do first.
Group 7 · Auth & session integrity    [x] checked — only a consultant writes it; another engagement's id is refused and its initiatives are not counted.
Group 8 · Security engineering        [x] checked — no credential added or printed; ids and the effect are checked on the server.
Group 9 · Regulation & compliance     [x] checked — the new column has no field for a person; a change is in the audit trail.
Group 10 · Code optimisation          [x] checked — one query for the names of a whole list, not one for each initiative.
Group 11 · Invariants, not instances  [x] checked — I1 to I8 each have a test; I8 is new here.

Tests added:           26 in test_initiative_authoring.py, test_inventory.py and test_handoff.py; initiative-form.test.ts (+4); initiative-authoring.spec.ts (+4); handoff.spec.ts extended.
Mutation-checked:      yes — 52 in pass 9 and one for the form's width in pass 10; sources equal by sha256 after.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:bc473cdb9fe5 (the changed files read whole, the others where they use a changed name)
Gates run:             2027-01-02 on 86d4d6c + this change.
                         API     one process: 952 passed, 2 skipped, in 16 min on a busy Mac
                         ruff    0.15.20, check and format: clean
                         web     npm test: 335 passed   tsc --noEmit: 0   lint: 14 errors, 7 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 75 passed in 15.5 min
                         production build and its suite: 10 passed
                         burndown: MATCH
                         Not checked by CI.
```

# Slice C — platforms, and what an application runs on

Built on `6ae76e7`. Red first, with only the new tests: 32 failed and 58 passed in `test_inventory.py`, 3 unit tests failed, and
both new browser tests. The Next.js 16.2.9 guide read for the new page:
`01-app/03-api-reference/03-file-conventions/page.md`. Nothing in the approved design had to change. Details it left open are
written into it: a platform gets `plat-<random>` and nothing is suggested, because there is no list of platform vendors; one
name can be in both lists; the ids on an application are stored once each, in one order; and I9. The settings page has one
card with two links, and each screen links to the other.

## Pass 12 — findings: 3

Scope: running — the API suite in three shards, the new tests after `test_connector_write_gate.py`, the browser tests, and a
read of the whole diff.

1. **`environment-parity`: a vendor typed by name lost the vendor's id once the API modules were loaded twice.** The shared
   function compared the class of the list with `is`. Only tests load the modules again, and CI does, in one process: 6 tests
   failed in that order and none alone. It compares the name of the list now.
2. **`gate-integrity`: a click in the new browser tests had no limit of its own.** On the old screens each test took the whole
   300 seconds. Every action in `inventory.spec.ts` has the usual limit now.
3. **`intuitive-journey`: the empty Platforms screen told everyone to add one,** also a stakeholder, who cannot. It says what a
   platform is now.

## Pass 13 — findings: 2

Scope: every new assertion, by planting 44 defects in the API, 10 in the web part's logic and 13 in the screens.

1. **`test-that-cannot-fail`: the answer to a name that is taken could have shown how another client writes it.** The filter by
   engagement was there and no test needed it. One does now.
2. **`test-that-cannot-fail`: "An platform you chose…" would have passed.** The tests read the whole sentence now, for both lists.

All are caught except two that change no answer: the first of two reads of the ids is not limited to the engagement, but the
second, which decides, is; and the platforms of an application are checked again when they were not sent. The sources are equal by sha256 before and after.

## Pass 14 — findings: 1

Scope: pictures of the four screens and the dialog at 375 and 1280 pixels, light and dark, with eight platforms and a name of
118 characters without a break; the keyboard alone; the browser console (nothing from these pages).

1. **`works-at-real-viewport-sizes`: a long platform name pushed the application's dialog 482 pixels sideways on a phone and 313
   on a desktop,** so the other fields and the buttons ran out of it. Red first in the browser test (460 pixels), then fixed
   in the form and the group; the test fails without either.

## Pass 15 — findings: 1

Scope: the first whole run of the browser suite on this slice's code (digest `092743ff`). It was stopped at the first failure.

1. **`failure-mode-visibility`: the reason for a refusal could be below the edge of the window,** so a person who pressed Add saw
   nothing happen. Slice B's own test found it, and only when the page happened to be scrolled that far. The form of an
   initiative, the applications of a step and the dialog of both lists had it. Three checks now put the button at the edge, or
   press Enter at the top of the dialog on a phone: all three failed each time, and pass with one shared component that
   scrolls to the reason. The workshop's picker was tried too: its reason cannot be pushed off, so it stays as it was.

## Pass 16 — findings: 0

Scope: the whole diff read once more, and the four suites. The API suite ran before pass 15, which changed nothing under
`services/api`. Everything else ran on the final code (digest `99dde615`, the same before the browser suite and after the
production suite).

- Siblings looked for: every reader and writer of applications uses the shared functions; a function that owns a platform
  counts as used; deleting an engagement takes its platforms with it, and no other engagement's.
- The whole API suite ran in one process, so the files that load the API modules again ran before this slice's tests, as on CI.
- Known and left, older than PB-108: in a low window the top of the workshop's step is cut off and cannot be scrolled to (filed afterwards as PB-177).

## Sign-off

Slice C. With it PB-108 is complete.

```
Group 1 · DRY & shared code           [x] checked — one store, one router body, one dialog and one screen serve both lists; only the texts and "Runs on" differ.
Group 2 · Quality / safety            [x] checked — the same checks on names, owners and dates as for applications; platforms go to no model and into no exported file.
Group 3 · Architecture / hygiene      [x] checked — no package; one table and one column; the application is locked before the platform, a removal takes only the platform.
Group 4 · Process                     [x] checked — approved design, open details and I9 added, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — 375 and 1280 pixels, dark and light, keyboard alone, a 118-character name; the two screens link to each other.
Group 6 · Signal integrity            [x] checked — "Platform not known" when nobody said; a refused removal lists the applications and says what to do first; the reason is always on the screen.
Group 7 · Auth & session integrity    [x] checked — only a consultant changes either list; another engagement's platform is refused.
Group 8 · Security engineering        [x] checked — no credential added or printed; ids are checked on the server.
Group 9 · Regulation & compliance     [x] checked — the audit trail says which facts changed and never a contact's name.
Group 10 · Code optimisation          [x] checked — two reads for both lists, not one for each application.
Group 11 · Invariants, not instances  [x] checked — I1 to I9 each have a test; I9 is new here.

Tests added:           30 in test_inventory.py (90 from 60, most run for both lists); inventory.test.ts (+1); inventory.spec.ts (+2, and two extended); initiative-authoring.spec.ts (one extended).
Mutation-checked:      yes — 67 in pass 13, the two widths in pass 14, the three places of pass 15; sources equal by sha256 after.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:d27fbd048d6d (the changed files read whole, the others where they use a changed name)
Gates run:             2027-01-02 on 6ae76e7 + this change.
                         API     one process: 982 passed, 2 skipped, in 10 min
                         ruff    0.15.20, check and format: clean
                         web     npm test: 336 passed   tsc --noEmit: 0   lint: 14 errors, 7 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 77 passed in 9.0 min
                         production build and its suite: 10 passed
                         burndown: MATCH
                         Not checked by CI.
```
