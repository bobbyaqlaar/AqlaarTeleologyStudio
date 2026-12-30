# Review — pb-117-unguarded-stream-lookup

Design: `.agent-rfc/designs/pb-117-unguarded-stream-lookup.md`

**Files:** the design's fourteen scope globs — two accessors
(`lib/constants/value-streams.ts`, `lib/constants/function-units.ts`), the seven
TS7053 call sites across five files, the shared slug helper's move out of
`lib/process/current-flow-model.ts`, the error-kind split
(`lib/engagement/engagement-error-kind.ts`, `app/engagements/[id]/error.tsx`),
three test files and `apps/web/ci-baseline.json`.

**Baseline before the change**, on `c43b0b3`:

```
npx tsc --noEmit                   45 errors, 7 of them TS7053
npm test                           173 pass, 0 fail
npm run lint                       543 errors, 8713 warnings
API suite                          401 passed
/engagements/eng-f27e122e/review   replaced by the error boundary
```

## Pass 1 — findings: 0

- `declared-vs-enforced` — **the finding behind the finding.** The crash that
  took down the sign-off screen was not undiscovered. `tsc` reported it:
  `components/review/review-workspace.tsx(311,25): error TS7053: Element
  implicitly has an 'any' type because expression of type 'string' can't be
  used to index type 'Record<ValueStreamType, …>'`. It was one of the 45 in
  **PB-113**, a count ratcheted since S5 and read by no one as a list. A
  checker whose output is a number stops being a warning. PB-117 and PB-113
  are the same defect at two distances.
- `grep-for-siblings` — **and a correction to PB-117's own backlog row.** That
  row said 34 `VALUE_STREAM_META[…]` sites in 16 files, "candidates, not
  confirmed". Re-read one by one, most are already guarded and fall back for a
  custom slug: `components/streams/stream-tabs.tsx:35`,
  `stream-chip-bar.tsx:21`, `lib/process/current-flow-model.ts:53` and `:84`,
  `components/engagements/engagement-config-panel.tsx:64-71`,
  `app/engagements/[id]/page.tsx:78`,
  `app/engagements/[id]/streams/[streamId]/page.tsx:45`. The honest boundary is
  not a grep count but what the checker can prove: **seven** TS7053 errors, four
  indexing `VALUE_STREAM_META` and three `FUNCTION_UNIT_MAP`. All seven are
  fixed. The row's number is corrected in the archive entry rather than left
  standing.
- `validate-on-the-receiving-side` — OK. The guard is in the lookup, not
  re-written at seven call sites: `streamMetaFor(id)` always returns a meta,
  `functionUnitMeta(id)` returns `FunctionUnitMeta | null`. Null rather than a
  fallback for the second because all three callers already wrote
  `row.functionUnit ? … : null`; what none handled was a present id resolving
  to nothing.
- `one-catalog` / `no-copy-paste` — OK. `titleFromCustomSlug` was private to
  `lib/process/current-flow-model.ts`. Copying it into the constants module
  would have been a second answer to "what is this stream called", so it
  **moved down** to `lib/constants/value-streams.ts` and `current-flow-model.ts`
  now imports it. Checked for a cycle before moving: that file already imports
  `VALUE_STREAM_META` from the constants module, so the dependency already ran
  that way.
- `failure-is-not-a-result` — OK, on both halves. A custom stream's label is a
  real label (`"Claims Intake"`), never `""` — an empty label on screen reads as
  "no name", which is a different fact from "named by the engagement". And a
  crashed render is no longer reported as a load failure.
- `ambiguous-signals` — OK, and it is the second defect. `engagementErrorKind`
  put everything that was not 404/403/401 into `"failed"`, whose screen says
  *"The API did not return this view."* Every request on the crashing page
  returned **200**. `"unexpected"` is now returned when nothing says the backend
  was involved, and `app/engagements/[id]/error.tsx` renders **"This screen
  failed to render — The error is in the app, not the service. Retrying
  re-renders it; it does not retry a request."** `LoadFailedState` is unchanged:
  its copy is true for the case it still names, and five other callers render it.
- **A regression I introduced, caught by an existing test.** The first version
  returned `"failed"` from inside the `BackendApiError` branch, before the auth
  check — so a 401 became `"failed"` instead of `"auth"`, and
  `engagement-error-kind.test.ts`'s first test failed. `isAuthRequiredError`
  answers true for **both** 401 and 403 (`lib/api/auth-required-error.ts:10-12`),
  and 403 is `"denied"` on this screen, so the order is: 404/403, then auth,
  then the `BackendApiError` tail, then `"unexpected"`. Fixed and re-run green.
  Worth recording: the existing suite caught it before the browser did.
- `guards-must-be-able-to-fail` — OK. Seven new assertions across two test
  files, and all of them were **red before the code**: `streamMetaFor` and
  `titleFromCustomSlug` did not exist (`is not a function`), and
  `engagementErrorKind(new TypeError(...))` returned `"failed"` where the test
  expects `"unexpected"`. Then green.
- **Verified in a browser, both halves, on the engagement that crashed.**
  `next dev` on 3001, API on 8000, `eng-f27e122e` (streams include
  `custom-claims-intake`):
  - `/review` renders. The submit row reads **"Submit O2C", "Submit Claims
    Intake", "Submit P2P", "Submit C2M", "Submit H2R", "Submit T2R"** — the
    custom stream now carries a real label beside the five canonical ones, and
    that button is the exact element that used to throw.
  - the error copy was tested by **re-introducing a crash** at the same line
    behind a cast, reloading, and reading the boundary: it now says *"This
    screen failed to render … The error is in the app, not the service."* where
    it used to say *"Could not load engagement … The API did not return this
    view."* The file was restored from a copy and the page re-checked green.
- `test-the-contract` — OK. The tests assert what the accessors return for a
  custom slug, for every canonical id, and for junk (`""`, `"custom-"`,
  `"not-a-stream"`, `"O2C"`), and what the error kind is for a `TypeError`
  versus a 503, 418, 404 and 403 — not that a helper was called.
- **An existing source-text pin had to move.** `lib/nested-honesty.test.ts:97`
  pins the success message's source, accessor name included, to assert
  `setStatusMessage` runs only after the awaited call returns. The property it
  guards is the ordering, not the accessor, so only the name in the regex
  changed and the assertion around it is untouched. Noted because editing a
  test to make a suite pass is exactly the move that needs justifying.
- `gate-integrity` — OK, and the ratchet moved the right way.
  `apps/web/ci-baseline.json` `tsc_errors` is lowered **45 → 38**, which is the
  measured count, in this commit, as `ci-web.yml` instructs when a count falls.
  It is never raised. `eslint_errors` was re-measured at **543** and left alone.
  After this, `grep TS7053` over a fresh `tsc` run returns **nothing**.
- `no-redundant-artifacts` — OK. `VALUE_STREAM_META`, `FUNCTION_UNIT_MAP`,
  `streamShortLabel` and `LoadFailedState` are all kept and still used. The
  provably-safe `VALUE_STREAM_META[…]` sites that `tsc` does not flag — those
  indexing a value it can see is canonical — are **left alone**: changing them
  would be churn outside the proven class.
- **The limit this fix does not reach, declared.** Next.js redacts a **server**
  component's error before a client error boundary sees it, so a server-side API
  failure arrives as a plain `Error` and now reads `"unexpected"`. That is not
  worse than before — it previously read `"failed"` and asserted an outage on
  the same absent evidence — but it is not a full answer. PB-117's own case is a
  client component (`ReviewWorkspace` is `"use client"`), which is not redacted.
  Written into the function's doc comment, not left for the next reader to find.

**The three levers this repository obliges a pass to declare.**

- `keyboard-and-screen-reader-operable` — **checked.** The repaired labels are
  the accessible names of real `<button>` elements: the accessibility tree
  reports `button "Submit Claims Intake"`, where before the page had no buttons
  at all because it did not render. No focus order, tab stop or control is added
  or moved.
- `works-at-real-viewport-sizes` — **n/a.** No layout, spacing or breakpoint is
  touched; the changes are label text, a lookup and an error branch. The new
  error frame reuses `NamedStateFrame`, already used by the three sibling
  branches in the same file.
- `matches-the-existing-component-language` — **checked.** The new branch uses
  `NamedStateFrame` with `tone="error"` and a `buttonVariants({ variant:
  "outline" })` control, which is what `LoadFailedState` and the missing/denied
  branches beside it already use. No new primitive.

**Next.js guide read:**
`apps/web/node_modules/next/dist/docs/01-app/03-api-reference/03-file-conventions/error.md`
(next@16.2.9), per `apps/web/AGENTS.md`, because this change edits an
`error.tsx` boundary. Three things came out of it, and two changed what is
written above:

1. It **confirms the declared limit** rather than leaving it as my inference:
   *"Errors forwarded from Server Components show a generic message with an
   identifier"*, and the serialized `message` reaching the client in
   development *"is different in production"*. So the redaction note in
   `engagementErrorKind`'s doc comment is the documented behaviour, not a guess.
2. It **changes how the new copy should be read.** Since `v16.2.0` the
   recommended prop is `unstable_retry`, which re-fetches and re-renders;
   `reset`, which this boundary uses, *"clear[s] the error state and
   re-render[s] the error boundary's children **without re-fetching**"*. The
   new branch says *"Retrying re-renders it; it does not retry a request"* —
   which is exactly what `reset` does, so the sentence is accurate for the
   control it sits next to. That was checked against the guide, not assumed.
3. **A migration this slice does not take.** The guide says to prefer
   `unstable_retry` in most cases. Switching would change the behaviour of this
   boundary's other branches too, and it is an `unstable_`-prefixed API; that is
   a decision about the whole boundary, not part of fixing PB-117. Left as it
   is, named here rather than silently skipped. `error.tsx` must be a Client
   Component, which this one already is.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one accessor per Record rather than a guard at seven call sites; titleFromCustomSlug moved down instead of copied; nothing duplicated
Group 2 · Quality / safety            [x] checked — seven implicit `any`s removed, none added; no @ts-expect-error, no cast, no eslint disable; the 401 ordering regression was caught by the existing suite and fixed
Group 3 · Architecture / hygiene      [x] checked — the fix is in the lookup, beside the catalog; provably-safe call sites left alone; the server-component redaction limit is declared in the code
Group 4 · Process                     [x] checked — own design record, tests red before the code, one commit, both trailers; the one existing test edited is justified in Pass 1
Group 5 · Intuitive UI                [x] checked — a screen that did not render now does, with the custom stream named; the error it shows when it does fail names the right system
Group 6 · Signal integrity            [x] checked — "the API did not return this view" is now said only when a BackendApiError says so; both halves verified in a browser
Group 7 · Auth & session integrity    [x] checked — engagementErrorKind touches the auth path: 401 -> auth and 403 -> denied are unchanged and asserted, verified after a regression of mine broke 401

Unverifiable-by-machine levers:
  keyboard-and-screen-reader-operable     [x] checked — the repaired labels ARE accessible names;
                                          the tree reports button "Submit Claims Intake" where the
                                          page previously rendered nothing at all
  works-at-real-viewport-sizes            n/a — no layout, spacing or breakpoint touched
  matches-the-existing-component-language [x] checked — the new error branch reuses NamedStateFrame
                                          and buttonVariants, as its three sibling branches do

Tests added:           lib/constants/value-streams.test.ts — 4 (canonical meta preserved; a custom
                         stream gets a real label; junk ids still yield strings; the slug title is
                         one shared definition)
                       lib/engagement/engagement-error-kind.test.ts — 2 (a render error is not a
                         service outage; a backend failure still is)
                       All six red before the code: four as "is not a function", one as
                       'failed' != 'unexpected'.
Tests changed:         lib/nested-honesty.test.ts — the accessor name in one source-text pin. The
                       ordering property it asserts is untouched.
Mutation-checked:      the accessors are covered by their own red-then-green tests, and the error
                       copy was checked by RE-INTRODUCING the crash in the browser and reading the
                       boundary, then restoring the file and re-checking the page renders.
Fixtures re-pinned:    apps/web/ci-baseline.json — tsc_errors 45 -> 38, the measured count, lowered
                       in this commit as ci-web.yml instructs. eslint_errors re-measured at 543,
                       unchanged. .agent-rfc/fixtures/knowledge_graph.json rebuilt here.
Gates run:             ci-web.yml's three steps, extracted from the workflow and run as CI will:
                         Unit (npm test)                 179 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     543 / baseline 543 exit 0
                       npx tsc --noEmit | grep TS7053                       no matches
                       API suite (Postgres 5434 + Fuseki 3030 up)           401 passed
                       bash .githooks/process-gate kg check                 green
Browser:               eng-f27e122e (custom-claims-intake). /review renders; the submit row reads
                       "Submit Claims Intake" beside the five canonical streams. With the crash
                       re-introduced, the boundary reads "This screen failed to render — The error
                       is in the app, not the service", not the API message.
Not run:               Playwright — ots-keycloak-1 is stopped, sso-required fails closed without
                       Keycloak on 8081. No e2e run is claimed.
Known, declared:       a SERVER component's error is redacted by Next before the boundary sees it,
                       so a server-side API failure now reads "unexpected". No worse than the
                       previous behaviour, which asserted an outage on the same absent evidence,
                       but not a full answer. In the function's doc comment.
                       PB-113 keeps the remaining 38 tsc errors and 543 lint errors.
GitHub Actions:        still has executed nothing. 53 commits ahead of origin/main and unpushed.
```

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `review-workspace.tsx`, `nested-honesty.test.ts`. The sign-off above is for this design's own work and is not repeated.

`streamMetaFor` is still what the submit message uses. The card's names come from `resolveStreamDisplay`, which falls back to the slug for a custom process. No closed `Record` is indexed. The test keeps its pin on the lookup; the assertion it lost could never fail.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
