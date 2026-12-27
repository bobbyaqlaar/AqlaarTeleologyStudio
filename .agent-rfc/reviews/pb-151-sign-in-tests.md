# Review — pb-151-sign-in-tests

Design: `.agent-rfc/designs/pb-151-sign-in-tests.md`

**Files:** `e2e/lib/keycloak.ts`, `e2e/sso-required.spec.ts`, backlog, archive,
burndown, levers' gate readings, manual script § 6, `handoff.md`, the
knowledge-graph fixture. All in scope. No product file.

## Measurements

**Red first**, on `158a329` with a Keycloak made from the current realm file:
5 passed, 4 failed. Three timed out waiting for a role button; the deep link
did not show the list's text. With only the wait fixed: 7 passed, 2 failed, and
the second of the two causes hidden behind it appeared (one text, two matches).

**After:** 9 passed in 33.7s, normal time limits, the owner's recreated Keycloak.

**Mutations**, each fix undone alone in a scratch copy, sharing the servers:

| | Undone | Result |
|---|---|---|
| M1 | the wait in `loginViaKeycloak` | times out on `button /consultant/i` |
| M2 | the two names | strict mode: 2 elements |
| M3 | the deep link's wording | "Sign in to see engagements" not found |

## Pass 1 — findings: 2

1. **`failure-mode-visibility`: the green deep-link test hides a limit.** The page
   comes with HTTP 500, and `engagement-error-kind.ts` says a production build
   redacts the error it is sorted by. The suite runs the dev server. Not a test
   fix: filed as **PB-152**, marked as read in the code and not measured.
2. **`docs-match-behaviour`: a stale Keycloak container looks like a broken API.**
   Three of the first run's six failures were its 401s. Manual script § 6.2 now
   names the message and the command, and what that command drops.

## Pass 2 — findings: 1

1. **`aggregates-name-their-scope`: "for the first time" was not known.** Removed
   from the archive row; the design says what the records show.

## Pass 3 — findings: 2

1. **The burndown edit cut off the end of `BURNDOWN.md`**, 24 lines of its check
   script: the table was pasted by splitting on a marker that the script also
   contains. The check still said MATCH because it ran from a copy saved before
   the edit. Restored from `158a329`; the check now runs from the file.
2. **Chart 1's scale stopped at 130** and scope is 133. Raised to 140.

## Pass 4 — findings: 0

Scope: the whole diff again. No budget added or raised: the new wait uses the
config's default. The deep-link test keeps its other two checks. No password is
written or printed. These specs still leave their engagements behind, as before;
the runs' 15 were deleted by hand through the API (all 204).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one wait, in the helper every sign-in test uses.
Group 2 · Quality / safety            [x] checked — a page with no way in fails on that line, not after five minutes.
Group 3 · Architecture / hygiene      [x] checked — test files only, no package. PB-151 archived, PB-152 opened.
Group 4 · Process                     [x] checked — design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; the signed-out deep link was read in the browser.
Group 6 · Signal integrity            [x] checked — "not drawn yet" is no longer read as "not there".
Group 7 · Auth & session integrity    [x] checked — 401 without a token, 200 with one, refresh, and the signed-out screens all pass.

Tests added:           none new; one helper and two tests changed
Mutation-checked:      yes — 3 of 3.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on 158a329 + this change.
                         e2e  sso-login + sso-required, --workers=1: 9 passed in 33.7s
                         web  npm test: 276 passed
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         burndown: MATCH
                         kg check: green after the rebuild
                         Not run: the API suite (no Python changed; CI on 158a329: 554 passed, 1 skipped); the other chromium specs (they do not use the changed helper); CI (nothing was pushed).
```
