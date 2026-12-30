# Review — pb-113-type-errors

Design: `.agent-rfc/designs/pb-113-type-errors.md`

**Files:** 26 under `apps/web` (types, services, view models, components, one
new test file), `apps/web/ci-baseline.json`, `.github/workflows/ci-web.yml`,
`services/api/tests/test_ci_workflow_refs.py`, backlog, burndown, levers' gate
readings, `handoff.md`, the knowledge-graph fixture. All in scope.

Next guide read: `apps/web/node_modules/next/dist/docs/01-app/` (next@16.2.9),
`03-api-reference/03-file-conventions/error.md`, for what a production build
shows when a render throws.

## Measurements

**Red first**, on `2c17ef7`: `npx next build` exits 1 at
`app/engagements/[id]/connectors/page.tsx:37`; `tsc --noEmit` reads 37.
**After:** `npm run build` exits 0; `tsc` exits 0 with no output. CI's own
"Type errors do not increase" step, run by hand: `0`, baseline `0`, exit 0.

**Mutations**, in a scratch copy, each file's sha256 checked after its restore:

| | Undone | Fails on |
|---|---|---|
| M1 | presenter uses the closed stream list | `Cannot read properties of undefined (reading 'shortLabel')` |
| M2 | a custom function has no name on its chip | the "Loss Team" assertion |
| M3 | the field map prints the raw slug | the "Claims Intake" assertion |
| M4 | the Ask buttons read `label` | `no button reads SAP S/4HANA` |
| M5 | no build step in CI | ``no step in ci-web.yml runs `npm run build` `` |
| M6 | the build step has no gate tag | the tag assertion |
| M7 | the Next config skips type checking | the `ignoreBuildErrors` assertion |
| M8 | `scripts.build` does nothing | the `next build` assertion |

## Pass 1 — findings: 3

1. **`declared-vs-enforced`: widening the types showed crashes, not noise.** With
   `streamType` a `string`, `tsc` listed 7 lookups in the closed stream list that
   a cast had been hiding or the type had been denying: five in the presenter's
   slides, one in the agent schedule, one in the field map. A custom process
   would have thrown there, as PB-117's did. All use `streamMetaFor` now.
2. **`one-catalog`: a custom function had no name on the presenter's intro slide.**
   `functionUnitMeta` returns null for it; the chip now shows the slug's title.
3. **An `.d.ts` for `registerHooks` did nothing.** `@types/node` declares the
   module with `export =`, which cannot be augmented that way. The shape is typed
   inside the one test that uses it, and the design says so.

## Pass 2 — findings: 1

1. **`no-redundant-artifacts`: `updateEngagementConfig` in `lib/mock/store.ts` had two of the
   casts and no caller.** Removed rather than typed. The rest of that unused mock
   is left as it is.

## Pass 3 — findings: 0

Scope: the whole diff again. No `any`, no `@ts-ignore`, no `ignoreBuildErrors`;
the one new cast is on Node's own module in a test. No request changes: the
fourth argument the connector preview passed was never read. Not fixed, as
before: the presenter's ontology slide groups a custom function under
"Unassigned", and the 14 lint errors, which stay PB-113's.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the PB-117 accessors, no new helper.
Group 2 · Quality / safety            [x] checked — a custom process no longer crashes the presenter, the schedule or the field map.
Group 3 · Architecture / hygiene      [x] checked — no package; one unused function removed.
Group 4 · Process                     [x] checked — design first; red first; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — Ask's system buttons have names again.
Group 6 · Signal integrity            [x] checked — CI builds the app and is judged by exit code, not by "Compiled successfully".
Group 7 · Auth & session integrity    [x] checked — no auth code changed; two auth tests are typed, their assertions kept.

Tests added:           4 (3 web, 1 API)
Mutation-checked:      yes — 8 of 8.
Fixtures re-pinned:    KG fixture rebuilt; ci-baseline tsc_errors 37 -> 0.
Gates run:             2026-12-27 on 2c17ef7 + this change.
                         web  npm run build: exit 0
                         web  npm test: 279 passed (276 before)
                         tsc --noEmit: 0 (ratchet 0)   lint: 14 errors, 10 warnings (ratchet 14)
                         API  555 passed, 1 skipped (554 before)
                         ruff check and format: clean
                         burndown: MATCH
                         kg check: green after the rebuild
                         Not run: Playwright (it runs with PB-152, the next commit); CI (nothing was pushed).
```

## Pass 4 — findings: 0

Scope: PB-105 against this design, by reading the change in the ten web files. The sign-off above is for this design's own work and is not repeated.

Type errors stay at 0. No product code casts a value: the card takes `ValueStream` and `ReviewQueueItem` as they are. The one cast is in `sign-off.test.ts`, which builds partial queue items.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. Not checked by CI.
