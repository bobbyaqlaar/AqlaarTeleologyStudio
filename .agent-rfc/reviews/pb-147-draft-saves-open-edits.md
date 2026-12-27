# Review — pb-147-draft-saves-open-edits

Design: `.agent-rfc/designs/pb-147-draft-saves-open-edits.md` (PB-147 and PB-144)

**Files:** `teleology-workspace.tsx`, `teleology-row-editor.tsx`,
`lib/teleology/open-row.ts` and its test, `e2e/target-state-draft.spec.ts`,
`UserManual.md`, backlog, archive, burndown, levers' gate readings, `handoff.md`,
the knowledge-graph fixture. All in the design's scope.

## Measurements

**Red first**, in a browser against the real API on the stub: 4 of 4 failed, each
on its own assertion (the editor title, the two banners, the open "Add gap…" box).

**In the browser, after** (a new telecom engagement, deleted after: 204):

| Step | Read |
|------|------|
| Open Target State | O2C active; the table and the editor both say Order to Cash |
| Add a gap, do not save, "Draft with AI" | "Your changes were saved. AI drafted 1 row(s)…"; the typed gap first, the drafted one below it |
| Add another, "Submit for review" | **That one is gone**, green banner: PB-148 |

**Not measured:** a real model's draft; CI (nothing was pushed).

## Pass 1 — findings: 4

Scope: the whole diff, all seven groups.

1. **Edits on another row were lost.** Typing on O2C and drafting P2P reloads
   both. The first version saved the open row only. It now saves the row the
   edits belong to. Test extended first, and seen to fail.
2. **A saved change was not announced when the draft then failed.** The step bar
   is told after the save now, as "Save outcomes" does.
3. **A timer copied each row into the editor's own state.** In that gap an
   automatic save would have written one row's text onto another. The state moved
   to the page, tied to its row; the timer is gone.
4. **Found, not fixed:** Submit for review, Add row and editing a second row drop
   unsaved edits too. The owner was asked about drafts. Filed as **PB-148**; the
   manual now says submitting does not save.

## Pass 2 — findings: 1

Scope: every new assertion, by mutation, in a private copy; each edit confirmed
by sha256 and restored; an unmutated control passes first.

1. **`guards-must-be-able-to-fail`: writing O2C's edits onto the P2P row passed
   every test.** The worst thing this change could do, and the screen looked
   right. The test now reads every row back from the API, and it fires.

**21 of 21 fired**: 9 on the pure functions, 12 in the browser. The tests the
stronger spec touches were mutated again on the final code.

The copy's first dev server ran away: it had cloned the shared `.next` cache,
spawned hundreds of processes and used up the process table for several minutes.
It was stopped, nothing else on the machine was lost, and the copy then ran on a
fresh build folder under a process limit. Do not clone `.next`.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. Edits exist only where the editor
was editable; the API's own scope check is unchanged; a stream with no row still
shows the "Select a matrix row" card; no literal endpoint or wait length in the
spec; no credential. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — `fieldsToSave` serves the button and the automatic save; the editor's own copy of the row is gone.
Group 2 · Quality / safety            [x] checked — save fails: nothing drafted, text kept; draft fails: the banner says the text was saved.
Group 3 · Architecture / hygiene      [x] checked — the open row is derived, not stored; manual updated; PB-148 filed.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser. The editor is read-only while a draft runs, beside the button's spinner.
Group 6 · Signal integrity            [x] checked — a green banner hides no loss after a draft; submitting is PB-148.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code.

Tests added:           open-row.test.ts (4), target-state-draft.spec.ts (4)
Mutation-checked:      yes — 21 of 21.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on b488af9 + this change.
                         API  all 59 files, three disjoint groups: 237 + 143 + 174 = 554 passed, 1 skipped (554 before; no Python changed); "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 276 passed (272 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         e2e  --project=chromium --workers=1: 12 passed, 2 skipped, 0 failed in 5.5 min (8 passed before).
                              A first run was stopped: Fuseki was OOM-killed under it (PB-130) and was restarted
                         kg check: 459 files, 223 guardrails, 1,333 edges
                         Not run: e2e `sso-required` (needs Keycloak); CI (nothing was pushed).
```
