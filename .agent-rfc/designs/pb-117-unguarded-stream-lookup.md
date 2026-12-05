---
status: active
scope:
  - apps/web/lib/constants/value-streams.ts
  - apps/web/lib/constants/value-streams.test.ts
  - apps/web/lib/constants/function-units.ts
  - apps/web/lib/engagement/engagement-error-kind.ts
  - apps/web/lib/engagement/engagement-error-kind.test.ts
  - apps/web/app/engagements/[id]/error.tsx
  - apps/web/components/review/review-workspace.tsx
  - apps/web/components/ontology/goal-link-panel.tsx
  - apps/web/components/workshop/workshop-slides.tsx
  - apps/web/lib/mock/store.ts
  - apps/web/lib/nested-honesty.test.ts
  - apps/web/lib/process/current-flow-model.ts
  - apps/web/lib/services/review-service.ts
  - apps/web/ci-baseline.json
---
# PB-117 · A runtime string indexing a closed Record, and an error that blames the API

Backlog row: **PB-117**, `docs/PRODUCT_BACKLOG.md`, filed 2026-12-05 while
landing plan S7. Out of scope for
`.agent-rfc/designs/workshop-journey-remediation.md`, which does not list
`components/review/**`, `components/ontology/**`, `lib/mock/**`,
`lib/services/**` or `lib/constants/**`.

## Problem

**Two defects, one screen.**

**(a) The sign-off screen crashes on an engagement with a custom stream.**
`components/review/review-workspace.tsx:311` renders
`VALUE_STREAM_META[stream.type].shortLabel`. `VALUE_STREAM_META` is a
`Record<ValueStreamType, …>` with exactly five keys — `o2c`, `p2p`, `c2m`,
`h2r`, `t2r` (`lib/constants/value-streams.ts:3`). `ValueStream.type` is an open
`string`, documented at `lib/types/index.ts:67` as *"Canonical stream family or
`custom-*` slug from Step 1"*. So a custom stream resolves to `undefined` and the
render throws `TypeError: Cannot read properties of undefined (reading
'shortLabel')`. Reproduced in a browser on `eng-f27e122e`, whose streams include
`custom-claims-intake`: the whole screen is replaced by the error boundary. Not
reproduced on `eng-a774560a`, which has no custom stream.

**The type checker had already said so.** `npx tsc --noEmit` reports
`components/review/review-workspace.tsx(311,25): error TS7053: Element
implicitly has an 'any' type because expression of type 'string' can't be used
to index type 'Record<ValueStreamType, …>'`. It is one of the 45 errors
**PB-113** ratchets and does not fix. A crash that took down a screen was sitting
in a count nobody reads. That is the `declared-vs-enforced` half of this record:
a red checker treated as a number stops being a warning.

There are **seven** TS7053 errors in the tree, and they are one class — a
runtime string indexing a closed `Record`, producing `any` and `undefined`:

```
components/ontology/goal-link-panel.tsx(51,17)    Record<FunctionalUnit, FunctionUnitMeta>
components/ontology/goal-link-panel.tsx(53,32)    Record<ValueStreamType, …>
components/review/review-workspace.tsx(311,25)    Record<ValueStreamType, …>
components/workshop/workshop-slides.tsx(478,17)   Record<FunctionalUnit, FunctionUnitMeta>
components/workshop/workshop-slides.tsx(566,20)   Record<ValueStreamType, …>
lib/mock/store.ts(14,28)                          Record<ValueStreamType, …>
lib/services/review-service.ts(108,9)             Record<FunctionalUnit, FunctionUnitMeta>
```

`review-workspace.tsx(308,56)` is the same site's sibling: `string` passed where
`ValueStreamType` is declared (TS2345).

The earlier grep in PB-117's backlog row counted **34** `VALUE_STREAM_META[…]`
sites and called them candidates. Re-read one by one, most are already guarded
by `parseValueStreamId` and fall back for a custom slug —
`components/streams/stream-tabs.tsx:35`, `stream-chip-bar.tsx:21`,
`lib/process/current-flow-model.ts:53` and `:84`,
`components/engagements/engagement-config-panel.tsx:64-71`,
`app/engagements/[id]/page.tsx:78`, `app/engagements/[id]/streams/[streamId]/page.tsx:45`.
The honest boundary is not a grep count but **what the type checker can prove**:
the seven above. The row's "34 sites, only one exercised" is corrected by this
record.

**(b) A client render crash is reported as a backend outage.**
`app/engagements/[id]/error.tsx:52-57` ends in `LoadFailedState`, whose
description is fixed text: *"The API did not return this view. Try again when
the service is up."* (`components/engagements/load-failed-state.tsx:22`). Every
API request on the crashing page returned **200**. `engagementErrorKind`
(`lib/engagement/engagement-error-kind.ts:7`) separates 404, 403 and 401 and
puts *everything else* in `"failed"` — so a `TypeError` from this app's own
render and a 503 from the service are told apart nowhere and are reported as the
second. The error boundary sends whoever reads it to the wrong system.

## Approach

**(a) One safe accessor per closed Record, used at all seven sites.** Not a
`?.` sprinkled at each call: that would turn a crash into a silently blank label
and keep the type lie.

- `streamMetaFor(id: string)` in `lib/constants/value-streams.ts`, beside the
  existing `streamShortLabel`, which already does exactly this for one field.
  Canonical id → its meta. Custom slug → a derived meta: the slug title-cased
  for `label`, the same for `shortLabel`, and a description that says it is a
  custom process. It returns a value, never `undefined`, so no caller has to
  branch.
`titleFromCustomSlug` is today private to `lib/process/current-flow-model.ts`,
which already imports `VALUE_STREAM_META` from `lib/constants/value-streams.ts`.
Copying it would be a second definition of "what a custom slug is called"
(`no-copy-paste`, `one-catalog`), so it **moves down** into the constants module
and `current-flow-model.ts` imports it from there. The dependency already runs
in that direction, so no cycle is created.

- `functionUnitMeta(id: string): FunctionUnitMeta | null` in
  `lib/constants/function-units.ts`. **Null, not a fallback**, because all three
  callers already write `row.functionUnit ? FUNCTION_UNIT_MAP[row.functionUnit]
  : null` and handle the null — what they cannot handle is `undefined` from a
  present-but-unknown id, which is the actual bug.

`VALUE_STREAM_META` and `FUNCTION_UNIT_MAP` stay exported and unchanged: other
callers index them with a value that is genuinely canonical, and narrowing the
constants is a bigger change than this defect warrants.

**(b) Name the unexpected error.** `EngagementErrorKind` gains `"unexpected"`,
returned when the error is **not** a `BackendApiError` and not an auth error —
i.e. when nothing says the backend was involved. `error.tsx` renders a frame for
it that says the screen failed to render and that this is not a service outage,
with the same retry. A `BackendApiError` with any other status stays `"failed"`,
where *"The API did not return this view"* is true. `LoadFailedState`'s own copy
is **not** changed — it is correct for the case it names, and it is rendered by
five other callers.

**Known limit, declared not fixed.** A Next.js **server**-component error is
redacted before it reaches a client error boundary, so for those the boundary
sees a plain `Error` with a digest and will now read `"unexpected"`. That is no
worse than today — today it reads `"failed"` and asserts an API outage with the
same lack of evidence — but it is not a full fix either. PB-117's case is a
**client** component crash (`ReviewWorkspace` is `"use client"`), which is not
redacted. Named here rather than discovered later.

**One existing test moves with the rename.** `lib/nested-honesty.test.ts:97`
pins the success message's source text, accessor name included, to assert that
`setStatusMessage` runs only after the awaited call returns. The property it
guards is the ordering, not the accessor, so the regex is updated to the new
name and **nothing else about that assertion changes**.

**Baseline.** Fixing seven TS7053 errors plus the one TS2345 lowers
`npx tsc --noEmit` from **45**. `apps/web/ci-baseline.json` is lowered to the
measured number in this commit, as `ci-web.yml` instructs when a count falls.
PB-113 stays open for the rest.

## Pillars

- P1 applies — this record precedes the edit; scope is the seven TS7053 sites,
  the two accessors, the error-kind split and the ratchet file. PB-117 states
  the evidence and PB-113 owns the residue.
- P2 applies — searched before writing: `streamShortLabel`
  (`value-streams.ts:50`) already implements this fallback for one field, so the
  new accessor extends an existing idea rather than inventing one, and
  `titleFromCustomSlug` already exists in `lib/process/current-flow-model.ts` for
  the slug→title step. The knowledge graph gains no file: every path is tracked
  already. No dependency added.
- P3 n/a — no command, route, job or LLM call is added or moved; two pure
  functions and a branch in an existing error boundary.
- P4 applies — the failing-then-passing checks are: a unit test that
  `streamMetaFor("custom-claims-intake")` returns a usable label rather than
  throwing; a unit test that `engagementErrorKind(new TypeError(...))` is
  `"unexpected"` while a 503 stays `"failed"`; and the browser, where
  `/engagements/eng-f27e122e/review` renders instead of being replaced by the
  boundary. Mutation-checked by reverting each accessor to the raw index and
  confirming the test fires.
- P7 applies — stack rules hold: no `any` is introduced, and the point of the
  change is to remove seven implicit `any`s the checker reported. No new client
  component, no new hook, no Pydantic or async surface touched.
- P8 n/a — no telemetry is emitted or read.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 applies — the custom slug is **untrusted-ish content**: it comes from an
  engagement's Step 1 config, which a consultant types. It is rendered as a
  label, so it is escaped by React as text and never used as a key into
  anything, a URL, or markup. `titleFromCustomSlug` only splits on `-`/`_` and
  upper-cases; it does not interpret the value.
- P12 n/a — no credential, secret or `.env` name is touched.
- P13 applies — nothing gets weaker. No `@ts-expect-error`, no `any` cast, no
  eslint disable, no per-file ignore. The tsc baseline **falls**, which the
  ratchet permits and asks for; it is never raised. The proven half is the seven
  errors gone and the screen rendering; the declared gap is the server-component
  redaction above, and PB-113's remaining residue.
- P14 applies — one baseline is re-pinned: `apps/web/ci-baseline.json`'s
  `tsc_errors`, whose projection is "type errors at this commit", lowered to the
  measured count in the same commit. `eslint_errors` is re-measured and left
  alone unless it moves. The knowledge-graph fixture is rebuilt if it moves.
- P15 applies — this is the record's own subject. "The API did not return this
  view" must mean the API did not return this view; an unexpected render error
  gets its own words. The accessor side is the same rule: a custom stream's
  label is a real label, not an empty string that reads as "no name".
- P16 applies — if `streamMetaFor` is wrong for some slug the screen shows a
  poor label, not a crash, and the next rung (the engagement's own configured
  label, where the caller has it) is unaffected because the accessor is only a
  fallback. The error boundary keeps its retry on both branches, so neither
  classification traps the user.

## Deviations

none

## Dependencies

none — no package is added. Both accessors are written against constants and
types already in `apps/web/lib`.

## Levers

- `ambiguous-signals` — the record's core. One message meant two facts: "the
  service is down" and "this screen threw". They are now told apart.
- `failure-is-not-a-result` — a crashed render is not a load failure, and
  neither is an empty label; each gets its own words on screen.
- `declared-vs-enforced` — the type checker declared this crash and nothing
  enforced it. The fix removes the error rather than the report, and lowers the
  ratchet so it cannot come back unnoticed.
- `gate-integrity` — a gate reporting 45 for weeks is a gate nobody reads; the
  seven errors of one class are cleared so the remaining count means something.
- `grep-for-siblings` — the family was found by following the DATA (a runtime
  string indexing a closed Record), not the directory, and the boundary is what
  the type checker can prove rather than a grep count.
- `single-source-of-truth` — one accessor per Record, beside the Record, rather
  than a guard re-written at seven call sites.
- `validate-on-the-receiving-side` — the check lands where the value is
  accepted, in the lookup, not at each render that happens to remember.
- `test-the-contract` — the tests assert what the accessors return for a custom
  slug and what the error kind is for a TypeError, not that a helper was called.
- `no-redundant-artifacts` — `VALUE_STREAM_META`, `FUNCTION_UNIT_MAP`,
  `streamShortLabel` and `LoadFailedState` are all kept and reused; nothing is
  duplicated to make room for the fix.
