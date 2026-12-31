# Review — PB-170 to PB-176, seven problems found while recording the demo

Design: `.agent-rfc/designs/demo-findings.md`. Levers: `docs/review-levers.md`. Two commits: the screens
(PB-170, PB-173, PB-174), then the API (PB-171, PB-172, PB-175, PB-176).

# Commit 1 — the screens

Red first, on `9de006a` with only the new tests: 11 of the 12 unit tests failed. In the browser the pinned
column covered 143.9 px of the next one at 760 px, and the lowest contrast in dark mode was 1.18 to 1. The
editable diagram in light mode passed, as the design expects. The Next.js 16.2.9 guides read:
`01-app/01-getting-started/03-layouts-and-pages.md` (linking) and `11-css.md`.

## Pass 1 — findings: 3

Scope: by reading and running — the diff, the two new test files, against all seven groups.

1. **`test-that-cannot-fail`: the unit test of the step paths skipped a page it should read.** It compared
   `currentStep` with the step list by name, and `streams/[streamId]` still uses the old name `streams`.
   It now resolves the name the way the header does and checks every page that names a step.
2. **`test-that-cannot-fail`: the read-only diagram was looked for on a button no screen shows.** The Steps
   view is mounted without its diagram toggle. The test now reads the diagram as a stakeholder, who gets the
   read-only one, and first asserts that the consultant's is not read-only.
3. **`docs-match-behaviour`: `handoff.md` still listed the path as a defect nobody owns.** Removed.

One dark-mode run failed with 1.24 to 1 on the first start of the dev server after the colour was added, and
no run since has (three in a row, then the full suite). The page was right when looked at. The likely cause is
a stylesheet the dev server had cached before the edit; it was not proven.

## Pass 2 — findings: 0

Scope: every new assertion and every changed source line, by mutation; and the siblings.

- 16 defects planted in the source, each fails a unit test. The 16 assertions of the unit file negated in
  turn, each fails. The 11 assertions of the browser file negated in turn, each fails on its own line.
  Baseline green before and after, sources unchanged by sha256.
- `grep-for-siblings`: no other cell is pinned beside another; `BpmnEditor` is the only component that draws a
  diagram, and both screens use it; all 16 pages that set a path go through the changed header.
- Not changed, and known: the paths of Current Flow and Data Model disagree on where the process item leads
  (PB-052).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one colour token, one breadcrumb component; no new component.
Group 2 · Quality / safety            [x] checked — labels are rendered as text; no secret, no new input.
Group 3 · Architecture / hygiene      [x] checked — no package; the header decides what is hidden and tells the path so.
Group 4 · Process                     [x] checked — design approved first, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — the client's name is a link again on every page; the current page is marked for screen readers.
Group 6 · Signal integrity            [x] checked — the browser tests assert that they found the cells, lines and labels they measure.
Group 7 · Auth & session integrity    [x] checked — n/a, no request or role check changed.

Tests added:           readable-screens.test.ts (12), readable-screens.spec.ts (3)
Mutation-checked:      yes — see pass 2.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:668e6e8d48e1 (15 files; every one read)
Gates run:             2026-12-30 on 9de006a + this change.
                         web     npm test: 316 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 69 passed in 8.3 min
                         production build and its suite: 10 passed
                         API     not run for this commit, no Python file changed
                         burndown: MATCH
                         Not checked by CI.
```

# Commit 2 — the API

Red first, on the first commit with only the new and changed tests: 73 of 95 failed. Two mistakes in the audit
tests' own setup were corrected and that file run again: 30 of 34 failed, each because no entry was there. The
PDF test passed, as the design says it should: two bugs cancelled each other out.

## Pass 3 — findings: 6

Scope: by reading and running — the code diff, the new tests, the screens that show the new answers.

1. **`failure-mode-visibility`: a baseline reload that failed emptied the data model.** Found by the test that
   a refused load changes nothing. `reload_baseline` cleared the graph, then loaded the file. A load is now one
   request that replaces all or nothing, and `reload_baseline` is gone.
2. **`out-of-order-and-repeated`: demoting a shared concept was three requests**, so a failure after the first
   left a change that nobody recorded. It is one request now, and a test checks that a concept somebody else
   uses stays.
3. **`docs-match-behaviour`: the add, save and remove buttons would have said "your change may not have been
   stored"** when it was stored and only the audit entry was missing. The answer carries `saved: true` and the
   screen shows the API's own words. Four web files were added to the design's scope for this.
4. **`failure-mode-visibility`: a change that could not be read back was not recorded.** It is recorded now.
5. **`one-verdict`: linking a step the concept already shared with another looked like no change.** The check
   asks who holds the step, not only whether this concept does.
6. **`grep-for-siblings`: the new helper had the name of a function that uses the database**, and the check
   that no such call runs on the event loop (PB-132) refused it. Renamed.

Also found, older than this change: `test_credentials_from_env.py` reloaded `fuseki_client`, which made a second
`FusekiError` that the routers no longer caught. Ten tests failed whenever that file ran in the same process as
`test_ontology_add_class.py`; shown on the first commit too. It now puts the module back as it was.

## Pass 4 — findings: 7

Scope: every changed source line and every new assertion, by mutation on a copy of the tree. 63 defects planted
in the API and 8 in the web part; the 74 new API assertions and the 2 web ones negated in turn, each fails.
55 of the 63 were caught. One was a mistake in the planted defect itself, which did not compile; it was
corrected, planted again and caught.

1. to 7. **`test-that-cannot-fail`**: nothing noticed an attribute with a prefix (`x:id`) that comes last, a step
   name decoded twice when a removal is refused, the first provider's reason missing from the exception, a
   new concept recorded without its own address (two defects), an unchanged empty function recorded as a
   change, and the goal of another engagement named in this one's trail. Tests added or widened; all planted
   again, all caught.

## Pass 5 — findings: 2

Scope: a second read of the final diff, and the new patterns on broken text.

1. **`validate-on-the-receiving-side`: broken text made the new step pattern slow.** A saved diagram is not
   checked, and the steps are read on the event loop. 52 kB of tags that never close took 8.6 s (2.8 s with the
   old pattern, which took 17 s on spaces). Both patterns take linear time now: 340 shapes of quotes, spaces
   and letters, 0.002 s at worst. Red first: 3 of 4 cases failed.
2. **`no-dead-code`: half of that fix did nothing.** Removing it changed no result, and for a reason: whatever
   the quotes, a match crosses at most two later tags. It was taken out.

## Pass 6 — findings: 0

Scope: the final code, the documents, and the siblings.

- The patterns' defects and assertions planted and negated again: all caught. Sources unchanged by sha256.
- `grep-for-siblings`: all five drafting routes, all twelve routes that write a data model (a test reads the
  router and fails when a new one is not covered), every screen that shows such an answer.
- Not changed, and known. Other raw error text: `connectors_router.py:409`, `agents_router.py:1268`, and an
  unexpected error in a scheduled run (`agents_router.py:1826`). A write that times out may have landed without
  an entry. Two people who make the same change at the same moment may leave two entries. A saved diagram is
  still not checked as XML. PB-158: the PDF export's other text.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one place writes the audit entry, one sentence for five routes; one way to load a graph instead of two.
Group 2 · Quality / safety            [x] checked — a provider's text and keys stay out of answers (tested); names are escaped in the PDF; patterns are linear on broken text.
Group 3 · Architecture / hygiene      [x] checked — no package, no table, no endpoint; database work stays off the event loop.
Group 4 · Process                     [x] checked — design approved first and amended where the build went further, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — a change that is stored is not called lost; an AI failure says what to do next.
Group 6 · Signal integrity            [x] checked — the log names every provider's reason and holds an entry the trail could not take.
Group 7 · Auth & session integrity    [x] checked — no role check changed; a goal of another engagement is not named.

Tests added:           test_bpmn_step_names.py (40), test_model_unavailable.py (13), test_ontology_audit.py (35), test_handoff.py (+1), concept-form.test.ts (+1)
Mutation-checked:      yes — see passes 4 to 6.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
KG query:              kg:cee899d42f04 (73 files; the changed ones read whole, the others where they use a changed name)
Gates run:             2026-12-30 on 93f4733 + this change.
                         API     three shards: 877 passed, 2 skipped, in 9.8 min; ingest agent: 4 passed
                         ruff    check and format: clean
                         web     npm test: 317 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         e2e     --workers=1, both projects: 69 passed in 11.5 min, before pass 5 changed two patterns in bpmn_utils.py;
                                 run again on the commit itself, 12d7173: 69 passed in 13.8 min
                         production build and its suite: 10 passed
                         burndown: MATCH
                         Not checked by CI.
```
