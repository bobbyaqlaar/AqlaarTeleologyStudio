# Review — PB-105, step 7 signs off the work and hands it off

Design: `.agent-rfc/designs/pb-105-sign-off-handoff.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 3

Scope: by reading — the whole code diff, the new tests, and a pack made from sample content and looked at.
The browser specs, the mutations and the full suites were still to run.

1. **`ambiguous-signals`: "all 1 processes in scope are approved".** Seen in the first pack. It now reads
   "Every process in scope is approved", in the pack and on the card.
2. **Boundary: a process setting with no `type` would have failed the pack.** `stream_is_enabled` tolerates
   one, and the label lookup did not. It does now.
3. **`test-that-cannot-fail`: `nested-honesty.test.ts` had an assertion whose whole pattern was optional**,
   so it always passed. The refresh moved to one helper, and the test pins the helper and its three callers.

Checked and not a finding: the card and the pack count the same things (processes that are on, approved rows,
accepted initiatives with a process that is on), and use the same sentence for the sign-off state.

## Pass 2 — findings: 5

Scope: 41 changes to the API source and 17 to the web source, each run against the tests on scratch copies;
then the stored values the pack trusts, read against the routes that write them.

1. **`test-that-cannot-fail`: nothing said which of two approvals is shown.** Taking the first instead of the
   last passed. New test: approved, sent back, approved by a second name.
2. **The same for empty target-state rows.** Counting them as "left out" passed, because the test engagement
   had no such row yet. The test now loads them first and asserts they exist.
3. **The same for the client's own names.** The pack could have printed our names for a process or function
   the client had renamed. New test, both files.
4. **The same for an initiative whose processes are all switched off.** The scope test now holds one such
   initiative and one that is half in scope.
5. **`validate-on-the-receiving-side`: a theme list with a number in it failed the whole pack.** The
   target-state route takes any JSON for `orgAmbitions`. The pack now prints it as text. Test red first.

Two mutations survive and change nothing. Without the router's own gate an outsider still gets 404, because
`get_actor` depends on the same gate; the second layer is this repository's convention. Without the
"to approved" filter the last status event of an approved item is still its approval; the filter stays, so
that a status set without an event never names the wrong person.
All 17 web mutations and the other 39 API mutations fail a test.

## Pass 3 — findings: 0

Scope: the whole diff again with the fixes, the browser specs, the docs, and every remaining use of the old
route and labels. Only tests still open `/review`, which redirects. The card's counts and the pack's rows
follow the same rules (process switched on, row approved, initiative accepted), and neither is cut down to
the reader's own functions. Older dated reviews keep the old wording as history.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — PDF helpers, labels and the download helper reused; "in scope and loaded" is one function for progress and pack. The sign-off sentence exists in Python and TypeScript, each pinned by a test.
Group 2 · Quality / safety            [x] checked — typed text is escaped in the PDF and guarded against formulas in the CSV; no secret.
Group 3 · Architecture / hygiene      [x] checked — no package, table or migration. Two read routes, one router.
Group 4 · Process                     [x] checked — design first, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — status, counts and draft note on the card; a failed download says so beside its button.
Group 6 · Signal integrity            [x] checked — what is left out is counted, an edit after approval is shown, an unrecorded approver is said to be so.
Group 7 · Auth & session integrity    [x] checked — people outside the engagement get 404 on both files; each download is in the audit log.

Tests added:           test_handoff.py (14), sign-off.test.ts (3), handoff.spec.ts (2)
Mutation-checked:      yes — API 39 of 41, web 17 of 17. The two survivors change nothing (pass 2). Baseline green.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-30 on 52fce62 + this change.
                         API     754 passed, 2 skipped (740 and 2 before): 753 in three shards, then the pass 2 fix and its test; test_handoff.py and six files that scan the source were rerun after it (14 and 60 passed), not the whole suite. "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         web     npm test: 304 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 66 passed in 7.9 min
                         production build: 10 passed
                         burndown: MATCH
                         Not checked by CI.
```
