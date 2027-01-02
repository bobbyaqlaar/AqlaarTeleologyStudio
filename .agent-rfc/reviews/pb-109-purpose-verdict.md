# Review — PB-109, does it serve the purpose

Design: `.agent-rfc/designs/pb-109-purpose-verdict.md`. Levers: `docs/review-levers.md`. Seven slices, one commit each.
This record grows with each.

# Slice A — business values and the client's purpose

Red first, on `8a2d199` with only the new tests: 56 failed in `test_business_values.py`, one each in `test_handoff.py`,
`test_llm_stub.py` and `test_step4_target_state.py`, and the three web files could not be loaded. The Next.js 16.2.9 guide
read for the page: `01-app/01-getting-started/05-server-and-client-components.md`.

Nothing in the approved design had to change. Details it left open, and what was built:

- A value that a model makes up is dropped, on a drafted goal and on a drafted initiative. Before, it was stored.
- The goals prompt says that a value the evidence says nothing about gets an empty list. With seven to fill, a model
  would otherwise make something up.
- In the purpose dialog each value has one text box, one ambition per line, and not the goal editor's list with an Add
  button. Nothing typed there can be left behind unsaved.
- At most 20 ambitions for a value. The screen says so before it sends; a test reads the number from the API's file.
- Descriptions are in both lists, because the prompts need them too, and the parsing test compares them.
- `PATCH` of a goal still takes any key in `orgAmbitions`, as before this slice. Refusing one could block a row that holds an
  older key. Nothing shows such a key.
- `verdict_store.py` is not made yet: nothing of slice A needs it.

## Pass 1 — findings: 4

Scope: running — the API tests, the screens in a browser, and pictures at 1280 and 1600 pixels, light and dark.

1. **`works-at-real-viewport-sizes`: the value badges on Target State could not be read.** The words had the accent colour on
   a tint of it: a contrast of 1.99 in light mode and 3.81 in dark, where 4.5 is needed. The four older values had it
   too. The words have the normal text colour now; tint and border keep the accent. The browser test measures all seven.
2. **`works-at-real-viewport-sizes`: the hint in the box for "Internal - Experience" was cut off.** The label names the value
   already, so every hint says "Add one…".
3. **`test-the-contract`: the stakeholder in the browser test was a consultant again after a reload.** The page is reached by
   its links now, and the test waits for a read that is sent as the stakeholder.
4. **`single-source-of-truth`: two tests were wrong about the code they read** (an escaped apostrophe, a comment behind a
   number). Both read what they mean to read now.

## Pass 2 — findings: 5

Scope: every new assertion, by planting 45 defects in the API, 38 in the web part's logic and 19 in the screens. The API
and logic ones were planted in copies of the tree, the screen ones in place. The sha256 of each file is the same before
and after.

1. **`gate-integrity`: the first run of the API defects proved nothing.** The copies lacked a package, so every run failed for
   that. All were run again, and the script now needs a green run before it plants anything.
2. **`test-that-cannot-fail`: nothing held the prompt's rule about empty lists.** An assertion does.
3. **`test-that-cannot-fail`: "nothing reaches past the right edge" could not fail.** It measured the document, and this app
   scrolls a box inside it. It measures the section and the table now; both defects are caught.
4. **`test-that-cannot-fail`: a long word running out of its column was not noticed.** It is now.
5. **`test-that-cannot-fail`: the sentence for a lost answer was compared only in the part that two sentences share.**

One defect changes nothing and is not caught: without the router's own membership gate a stranger still gets 404, because
`get_actor` runs the same gate (`audit.py:102`). The line stays, as on every router.

## Pass 3 — findings: 3

Scope: the whole diff, read against the levers, and the first run of every API file.

1. **`environment-parity`: the stub model could not be loaded as `services.api.llm_stub`.** It imported the list of values by
   the short name. `test_llm_provider.py` noticed. The stub writes its seven answers out, as it did with four, and
   `test_llm_stub.py` holds them to the schema.
2. **`environment-parity`: PB-108's migration test failed because there is a newer migration.** It went back three steps and
   compared after going forward to the newest. It compares its own step now, and so does the new test, so slice B will
   not meet this.
3. **`irreversible-needs-confirmation`: a click beside the dialog threw away a typed purpose.** It does nothing now; Cancel,
   the cross and Escape still close it. The browser test clicks there.

## Pass 4 — findings: 0

Scope: the final code and the documents read once more, the siblings, and every suite on that code.

- `grep-for-siblings`: the four ids and labels, "org theme" and "Expected effect", searched in the whole repository. What is
  left is history, file and type names, and the demo data, which holds only the older four and is read as before.
- `implemented-not-invoked`: both routes are called by Target State; nothing is exported that nobody uses.
- `docs-match-behaviour`: the four product documents were compared with the screens and the routes.
- `environment-parity`: the new API test file passes alone, after `test_connector_write_gate.py`, and in one process with all.
- No stored goal or initiative changed: compared by SQL, up and down, over 24 of each that hold none, some or all of the
  first four values.

## Sign-off

Slice A.

```
Group 1 · DRY & shared code           [x] checked — one list of values for types, schemas, prompts and files; the copy for the screen is parsed by a test; one layout for the goal editor, the initiative form and the dialog.
Group 2 · Quality / safety            [x] checked — membership and role on both routes; text is bounded and shown as text; the second of two writers is told.
Group 3 · Architecture / hygiene      [x] checked — no package; one table, one router; database work stays off the event loop.
Group 4 · Process                     [x] checked — design approved first, tests red first, section A only. Not pushed.
Group 5 · Intuitive UI                [x] checked — 1280 and 1600 pixels, light and dark; the purpose also at 375; the reminder never blocks.
Group 6 · Signal integrity            [x] checked — not written, loading, could not be read and sign in are four different things; three checks that could not fail were found and repaired.
Group 7 · Auth & session integrity    [x] checked — by a hand-written table of roles; a lower recorded role counts; a stranger gets 404.

Tests added:           test_business_values.py (62), org-themes.test.ts (7), purpose.test.ts (5), initiative-form.test.ts (+2), business-values.spec.ts (7)
Mutation-checked:      yes — 102 defects planted, 101 caught, 1 changes nothing. See passes 2 and 3.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:fa36bdeb0b09 (190 files listed, most of them through the shared types file; the changed ones read whole, the others searched for the changed names)
Gates run:             2027-01-02 on 8a2d199 + this change.
                         API     one process, as CI runs it: 1,044 passed, 2 skipped, in 7.5 min; three shards: the same, in 7 min
                         ruff    0.15.20, check and format: clean
                         web     npm test: 350 passed   tsc --noEmit: 0   lint: 14 errors, 7 warnings (ratchet 14)
                         e2e     --workers=1, both projects, Fuseki restarted first: 84 passed in 5.8 min
                         production build: exit 0, and its suite: 10 passed
                         burndown: MATCH
                         Not checked by CI.
```
