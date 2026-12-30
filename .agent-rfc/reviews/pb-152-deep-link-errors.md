# Review — pb-152-deep-link-errors

Design: `.agent-rfc/designs/pb-152-deep-link-errors.md`

**Files:** `lib/engagement/require-engagement.ts` and `engagement-error-kind.ts`
with its test, `app/engagements/[id]/` (`error.tsx`, new `unauthorized.tsx` and
`forbidden.tsx`), new `components/engagements/engagement-denied-state.tsx`,
`next.config.ts`, `config/endpoints.json` and its reader, new
`playwright.production.config.ts` and `e2e/production-errors.spec.ts`, the ignore
lists and the two tests that watch them, `sso-required.spec.ts`, docs, the
knowledge-graph fixture. All in scope.

Next guides read, in `apps/web/node_modules/next/dist/docs/01-app/03-api-reference/`
(next@16.2.9): `03-file-conventions/error.md`, `unauthorized.md`, `forbidden.md`,
`04-functions/unauthorized.md`, `forbidden.md`,
`05-config/01-next-config-js/authInterrupts.md`.

## Measurements

**The options**, on one production build of `2c17ef7` in a throwaway copy, against
a fake API, `/workshop`:

| API | Before | Pages render a result | Middleware rewrite | Built |
|---|---|---|---|---|
| 401 | 500, "failed to render" | 200, sign-in | 401, sign-in | 401, sign-in |
| 403 | 500, "failed to render" | 200, no access | 403 | 403, no access |
| 404 | 404 | not measured | not measured | 404 |
| 503 | 500, "failed to render" | 200, service failure | 503 | 500, service failure |
| not running | 500, "failed to render" | 200, service failure | not measured | 500, service failure |
| our own crash | 500, "failed to render" | not measured | not measured | 500, "failed to render" |

The rewrite would need an API call of its own for each page view. The owner chose
the last column, with the experimental flag, on 2026-12-27.

**Red first**, the new spec on a production build of the old code: 7 failed, 2
passed (404 and the real crash). **After:** 10 passed in 26.7s; the tenth, a click
inside the app, was added after the first green run and is covered by M2 and M5.

**Mutations**, in a scratch copy, sha256 checked after each restore. M1–M7 are
production builds, several mutations to a build, each on its own tests:

| | Undone | Fails on |
|---|---|---|
| M1 | the sign-in button on the 401 screen | the button, 4 tests |
| M2 | the 403 screen shows other text | "You cannot see this", 2 tests |
| M3 | a 404 is rethrown | 404 expected, 500 received |
| M4 | an outage is not marked | "Could not load engagement", 2 tests |
| M5 | `authInterrupts` off | 401 and 403 expected, 500 received; the click test |
| M6 | Try again only resets | the failure screen is still there |
| M7 | every error is an outage | "This screen failed to render" |
| M8–M10 | the mark is ignored; any digest is a mark; the original error is lost | the two new unit tests |
| M11–M12 | lint reads `.next-production`; the config builds into `.next` | `lint-ignores.test.ts` |
| M13–M14 | a typed test or expect budget in the new config | `budgets.test.ts` |

## Pass 1 — findings: 3

1. **`failure-is-not-a-result`: Try again could never work after an outage.**
   `error.md`: `reset()` re-renders without fetching. It now refreshes the route
   too, and the unreachable test brings the API back and clicks it. M6.
2. **`docs-match-behaviour`: the sign-in spec said `error.tsx` answers a deep
   link.** It is `unauthorized.tsx` now. That test also checks for HTTP 401, on
   the real API.
3. **`fixture-truth`: the fake API answered `/progress` with an engagement**, and
   the page crashed on it. The real API never does that. It now answers only the
   addresses it names, and 404 for the rest.

## Pass 2 — findings: 2

1. **`grep-for-siblings`: only direct links were tested.** Inside the app
   Next.js fetches the page in the background, so a refusal arrives another way.
   One test added; it gives the same screen.
2. **`test-that-cannot-fail`: a unit assertion that a constant is not empty.**
   Removed.

## Pass 3 — findings: 0

Scope: the whole diff again. No API error text reaches the screen. The server log
keeps the original error with its status and stack. The 404 path is unchanged.
Declared, not fixed: an outage is HTTP 500 and not 503, because a page has no
supported way to send 503; `authInterrupts` is experimental, and the production
spec is what notices if an upgrade changes it; no CI job runs that spec.

## Pass 4 — findings: 0

Scope: the promises of the older designs whose files this change touches, asked
for by the stop gate. Their own records are unchanged; this pass is the record.

- PB-058: a 403 still says "You cannot see this", with no sign-in and no outage retry; 404 still does not say whether the engagement exists. PB-117: our own crash is still named as one.
- PB-118, PB-119: no address, port or credential in the new config or spec.
- PB-120: lint ignores the new build directory. PB-128, PB-129: test budgets come from `budgets.ts`; the main config's model settings are untouched.
- PB-151: the sign-in specs changed by one stricter check and a comment.
- PB-113, wizard steps 1–6, workshop remediation: `tsc` 0, and the whole browser suite below.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the existing state components; the 403 frame is one component now.
Group 2 · Quality / safety            [x] checked — 401, 403, 404, outage and crash each go one way, and a second failure returns to the same screen.
Group 3 · Architecture / hygiene      [x] checked — sorted in one place, no page changed, no package. PB-152 archived.
Group 4 · Process                     [x] checked — design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — a signed-out visitor has a way in, and Try again works.
Group 6 · Signal integrity            [x] checked — a signed-out visit is not a server fault; an outage still is.
Group 7 · Auth & session integrity    [x] checked — no token or cookie code changed; sign-in returns to the page that was opened.

Tests added:           12 (10 on a production build, 2 unit); 3 tests widened
Mutation-checked:      yes — 14 of 14.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-27 on a3804e2 + this change.
                         web  npm run test:e2e:production: 10 passed
                         web  npm test: 281 passed (279 before)
                         tsc --noEmit: 0 (ratchet 0)   lint: 14 errors, 10 warnings (ratchet 14)
                         API  555 passed, 1 skipped
                         e2e  31 passed in 6.3m (chromium 24, sso-required 7), Fuseki restarted first
                         burndown: MATCH
                         kg check: green after the rebuild
                         Not run: CI (nothing was pushed).
```

## Pass 5 — findings: 0

Scope: PB-105 against this design, by reading the change in `handoff/page.tsx`, `review/page.tsx`. The sign-off above is for this design's own work and is not repeated.

`/handoff` calls `requireEngagement` before it draws anything, so the four kinds of failure keep their screens and statuses. `/review` now answers a redirect first and the real status comes from `/handoff`.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. The production-build tests were not rerun for this pass; PB-105's own run was 10 passed. Not checked by CI.
