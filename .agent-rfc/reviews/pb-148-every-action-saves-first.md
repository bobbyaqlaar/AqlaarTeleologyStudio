# Review — pb-148-every-action-saves-first

Design: `.agent-rfc/designs/pb-148-every-action-saves-first.md`

**Files:** `teleology-workspace.tsx`, `teleology-row-editor.tsx`,
`e2e/target-state-draft.spec.ts`, `UserManual.md`, backlog, archive, burndown,
levers' gate readings, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

**Red first**, in a browser against the real API: 5 failed (all new), 4 passed
(PB-147's), each on its own banner or on the open "Add gap…" box.

**In the browser, after** (a new telecom engagement, deleted after: 204): a gap
added and not saved, "Submit for review" → the row is in review and the gap is
on it. Before this change the same steps lost it.

**Not measured:** approve and reject in a browser (they share `changeStatus` with
submit and reset, which are); a real model; CI (nothing was pushed).

## Pass 1 — findings: 3

Scope: the whole diff, all seven groups.

1. **Text typed during a save was dropped** when the answer replaced the row.
   Same loss, plain "Save outcomes" included. The editor is read-only while
   saving; `locked` and `saving` are one prop.
2. **Found, not fixed: leaving the page drops unsaved edits without asking**,
   "Continue to Gap Analysis" included. Filed as **PB-149**.
3. **Found, not fixed: the banner is off the screen.** It is at the top of the
   page and the buttons are under a long editor, so after "Submit for review"
   neither a success nor an error is in view. Filed as **PB-150**.

"Add row" also returned early with every button disabled if the API sent no row.
Fixed and tested, as PB-148 asked.

## Pass 2 — findings: 1

Scope: every new assertion, by mutation, in a private copy; each edit confirmed
by sha256 and restored; an unmutated control passes first.

1. **`guards-must-be-able-to-fail`: a rewrite that guarded nothing.** `refreshRow`
   had been changed to keep two row updates in one click. Mutating it back failed
   no test, and none could be written: moving saves first, so unsaved edits are
   always on the open row. The rewrite had also blanked the page once, on a reply
   with no row, caught on re-reading. The original is back.

**15 of 15 fired** on the rest: each action not saving first, a failed save
swallowed, a failed action hiding the save, the editor open during a save or a
draft, the page left disabled, a move that is silent or claims too much, and the
wrong row opened. The sixteenth is the point above; its text is now the code.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. An action whose save failed does
not run; edits exist only where the editor was editable; picking a row does
nothing while a save is running; no literal endpoint or wait length in the spec;
no credential. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one `saveEdits` for every caller; four status handlers are one `changeStatus`.
Group 2 · Quality / safety            [x] checked — save fails: the action does not run, the text stays; action fails: the banner says the text was saved.
Group 3 · Architecture / hygiene      [x] checked — manual updated; PB-149 and PB-150 filed.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser. The banner can be out of view after a click low in the editor: PB-150.
Group 6 · Signal integrity            [x] checked — "Submitted for stakeholder review." no longer hides a loss.
Group 7 · Auth & session integrity    [x] checked — the role checks on each action are kept as they were; the API's are unchanged.

Tests added:           target-state-draft.spec.ts (+5)
Mutation-checked:      yes — 15 of 15.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on 965a042 + this change.
                         API  all 59 files, three disjoint groups: 237 + 143 + 174 = 554 passed, 1 skipped (554 before; no Python changed); "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 276 passed (276 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         e2e  --project=chromium --workers=1: 17 passed, 2 skipped, 0 failed in 6.8 min (12 passed before).
                              The run before it: 16 passed, 1 failed (`seed-promote`), because Fuseki was
                              OOM-killed under it at 08:49:49 UTC (PB-130). Restarted, then the whole
                              suite was run again: the figure above
                         kg check: 459 files, 225 guardrails, 1,334 edges
                         Not run: e2e `sso-required` (needs Keycloak); CI (nothing was pushed).
```
