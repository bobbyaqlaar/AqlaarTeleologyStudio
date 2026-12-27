# Review — pb-149-save-on-leaving

Design: `.agent-rfc/designs/pb-149-save-on-leaving.md`

**Files:** `lib/navigation/use-save-on-leave.ts` (new), `teleology-workspace.tsx`,
`e2e/target-state-draft.spec.ts`, `UserManual.md`, backlog, archive, burndown,
levers' gate readings, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

**Red first**, in a browser against the real API: 3 of the 4 new tests failed, on
the missing message, the missing gap in the store and the missing question. The
fourth ("a link that does not leave the page saves nothing") is a guard and
passes before and after; mutations G4 and G5 show that it can fail.

**In the browser, after** (a new telecom engagement, deleted after: 204): a gap
added and not saved, saves made to fail, "Continue to Gap Analysis" from the
middle of the editor → still on Target State, the reason scrolled into view.
Saves working again, the same click → Gap Analysis opens and the gap is stored.

**Not measured:** Forward (the same code as Back); the header's and the
stepper's links to other pages, one by one (one listener serves every link; the
footer's is tested); Shift and Alt clicks, download and other-site links; a real
model; CI (nothing was pushed).

## Pass 1 — findings: 3

Scope: the whole diff, all seven groups.

1. **`screens-tell-the-truth`: a refused link looked dead.** The footer is always on
   screen and the banner is not. An error is scrolled into view now, for every
   action on the page. The success half of PB-150 stays open.
2. **`out-of-order-and-repeated`: Back during a save would send it twice.** The
   second could land after a status change. While a save runs, nothing is sent.
3. **`tsc` said 19, not 37.** Not an improvement: Playwright's `sso-required` server
   was stopped while writing `.next-sso-required/dev/types/routes.d.ts`, and a
   syntax error there makes `tsc` stop before it checks the code. Read again after
   the next run had rewritten the file. Noted in `handoff.md`.

## Pass 2 — findings: 2

Scope: every new assertion, by mutation, in a private copy; each edit confirmed
by sha256 and restored; an unmutated control passes first.

1. **`guards-must-be-able-to-fail`: the test did not see a link that opened anyway.**
   It read the address before the slow next page had arrived. It now counts the
   requests for that page: none while held, at least one after the save.
2. **The same, for the scroll.** The test never scrolled down, so the message was in
   view either way. It starts from the end of the editor now, and first asserts
   that the top of the page is out of view.

10 of 12 fired at first; **12 of 12** after those two: a link not held, or opened
after a failed save, or without saving, or never; a second click or Back sending
the save again; a new tab or a link to this page treated as leaving; Back not
saving; the browser not asking, or always asking; the error not scrolled to.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. Listeners exist only while there are
unsaved edits and are removed with them; a draft in progress has already saved, so
it does not hold a link; only same-origin links are followed; no literal endpoint
or wait length in the spec; no credential. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — `saveThen` and `saveEdits` reused; one value says what is unsaved.
Group 2 · Quality / safety            [x] checked — save fails: the page stays with the text. On Back it cannot; the design says so.
Group 3 · Architecture / hygiene      [x] checked — one hook, no shell component touched; manual updated; PB-150 narrowed.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser; the reason for a refusal is in view.
Group 6 · Signal integrity            [x] checked — a `tsc` count that looked better was a broken file, not a fix.
Group 7 · Auth & session integrity    [x] checked — no role check changed; the API's are unchanged.

Tests added:           target-state-draft.spec.ts (+4)
Mutation-checked:      yes — 12 of 12.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on ad3a716 + this change.
                         API  all files, three disjoint groups: 237 + 143 + 174 = 554 passed, 1 skipped (554 before; no Python changed); "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 276 passed (276 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         e2e  --project=chromium --workers=1: 21 passed, 2 skipped, 0 failed in 7.5 min (17 passed before),
                              on a restarted Fuseki, which ended at 2.13 GiB (PB-130)
                         kg check: 460 files, 229 guardrails, 1,335 edges
                         Not run: e2e `sso-required` (needs Keycloak); CI (nothing was pushed).
```
