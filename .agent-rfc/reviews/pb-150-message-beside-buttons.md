# Review — pb-150-message-beside-buttons

Design: `.agent-rfc/designs/pb-150-message-beside-buttons.md`

**Files:** `teleology-workspace.tsx`, `teleology-row-editor.tsx`,
`e2e/target-state-draft.spec.ts`, backlog, archive, burndown, levers' gate
readings, `handoff.md`, the knowledge-graph fixture. All in scope.

## Measurements

**Red first**, in a browser against the real API: the new test failed on "Target
outcomes saved.", found on the page with 0 of it in the viewport.

**In the browser, after** (1211 × 908, a new telecom engagement, deleted after):
"Save outcomes" and "Submit for review" each answer directly under the buttons,
all of it on the screen, and the page does not move.

**Not measured:** Approve and Reject in a browser (they share `changeStatus` with
Submit, which is); a phone-sized screen; CI (nothing was pushed).

## Pass 1 — findings: 1

Scope: the whole diff, all seven groups.

1. **Under the buttons can still be off the screen.** With the buttons on the last
   visible line, a message under them would be below it. The smallest scroll that
   shows it is done, and none when it is visible already.

## Pass 2 — findings: 0

Scope: every new assertion, by mutation, in a private copy; each edit confirmed
by sha256 and restored; an unmutated control passes first.

**8 of 8 fired:** a save, a failed save, a submit or a refused submit answering at
the top; a move answering at the buttons; a message under the buttons not brought
into view; an error at the top not scrolled to; the message shown twice.

## Pass 3 — findings: 0

Scope: the whole diff again, after the gates. One banner state, so one message;
every caller of `showBanner` read and its place checked; no literal wait length or
endpoint in the spec. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the same `StatusBanner`, built once and put in one of two places.
Group 2 · Quality / safety            [x] checked — what happens on failure is unchanged.
Group 3 · Architecture / hygiene      [x] checked — one new prop; PB-150 archived.
Group 4 · Process                     [x] checked — owner's decision quoted in the design; design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — read in the browser; the buttons do not move from under the pointer.
Group 6 · Signal integrity            [x] checked — success and failure are both said where the click was made.
Group 7 · Auth & session integrity    [x] n/a — no role check touched.

Tests added:           target-state-draft.spec.ts (+1)
Mutation-checked:      yes — 8 of 8.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on a8d17e4 + this change.
                         API  all files, three disjoint groups: 237 + 143 + 174 = 554 passed, 1 skipped (554 before; no Python changed); "LIVE OLLAMA TEST: NOT RUN"
                         web  npm test: 276 passed (276 before)
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: 187 files already formatted
                         e2e  --project=chromium --workers=1: 22 passed, 2 failed in 4.1 min (21 passed, 2 skipped before).
                              The 2 are `sso-login`: Keycloak was up for the first time today, and
                              `OTS_E2E_SSO_PASSWORD_*` was not in the shell. With both passed in from
                              `.env`, those two passed (2 passed); the other 22 were not run again
                         kg check: 460 files, 231 guardrails, 1,335 edges
                         Not run: e2e `sso-required` (needs Keycloak); CI (nothing was pushed).
```
