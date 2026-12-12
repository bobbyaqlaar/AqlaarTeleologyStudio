# Review — pb-133-model-unavailable-on-screen

Design: `.agent-rfc/designs/pb-133-model-unavailable-on-screen.md`

**Files:** `apps/web/lib/ai/model-source.ts` (new),
`apps/web/lib/ai/model-source.test.ts` (new), `apps/web/lib/types/index.ts`,
`apps/web/lib/services/process-service.ts`, `apps/web/lib/api/agent-service.ts`,
`apps/web/components/ai/gap-suggestions-drawer.tsx`,
`apps/web/components/process/process-workspace.tsx`,
`apps/web/components/initiatives/initiatives-workspace.tsx`,
`apps/web/ci-baseline.json`, `docs/PRODUCT_BACKLOG.md`,
`docs/PRODUCT_ARCHIVE.md`, `docs/UserManual.md`, `docs/manual-test-script.md`,
`docs/review-levers.md`, `handoff.md`, `.agent-rfc/fixtures/knowledge_graph.json`.

Every path was checked with `pg._any(path, pg.design_scope(text))` before its
edit; all in scope, no widening. `components/initiatives/initiative-card.tsx`
reads per-item `source` correctly and was read, not edited (out of scope by
design).

**Next.js guide read** (`apps/web/AGENTS.md`, next@16.2.9):
`node_modules/next/dist/docs/01-app/01-getting-started/05-server-and-client-components.md`
— the `"use client"` boundary pulls the drawer's imports into the client
bundle, so `lib/ai/model-source.ts` needs no directive; the new prop
(`string | null`) is serializable.

## Measurements

| what | before | after |
|------|--------|-------|
| `cd apps/web && npm test` (generated dirs cleared) | 254 pass | **266 pass**, 0 fail |
| API suite (`uv run … pytest services/api/tests`) | 489 passed | 489 passed |
| `npx tsc --noEmit` | 38 (one is `initiatives-workspace.tsx(166,11) TS2367`: `"claude" \| "openrouter"` vs `"heuristic"`) | **37** |
| CI ratchet steps, run as `ci-web.yml` runs them | — | `tsc errors: 37 baseline: 37` exit 0; `eslint errors: 14 baseline: 543` exit 0 |
| `npm run lint` | 14 errors, 10 warnings | 14 errors, 10 warnings (the two errors in `initiatives-workspace.tsx` are `set-state-in-effect` at lines 128/145, present with this change stashed) |
| new test file, red (module written, nothing wired) | — | 6 fail / 6 pass: service, four drawer tests, wiring fail; the six pure-reading tests pass because the reading was written first, and are proved by mutation instead |
| host memory while deciding on a live screen check | — | swap 4.03 GB used of 5.12 GB, ~75 MB free pages: no `next dev` started (PB-130) |

The drawer is proven by rendering the **real** `GapSuggestionsDrawer` with
`react-dom/server` inside `npm test` (probed first: it renders under
`tsx --test`). No browser or e2e run was made. That leaves the live screen
unproven: the drawer's mount in `process-workspace` is pinned only by a
source-level assertion.

## Pass 1 — findings: 6

1. **Redundant header badge in the non-collapsible drawer.** The first build
   put *AI unavailable* in the non-collapsible header as well as in the body
   note. The body is always open there, so the badge repeated the note. No test
   covered it. Removed (`every-line-earns-its-place`).
2. **Two meanings under one name.** `describeInitiativeDraft` counted
   score-drafted items with `item.source === MODEL_UNAVAILABLE_SOURCE`. An
   *initiative's* `"heuristic"` means "drafted from alignment scores". That is
   not "the model failed" (`ambiguous-signals`). It now uses
   `SCORE_CANDIDATE_SOURCE`, documented as the other reading. Mutation S13
   pins it.
3. **The ratchet was not lowered.** `tsc` measured 37 and `ci-baseline.json`
   still said 38. Lowered, with the reason in `_about`.
4. **Docs described the old screen.** UserManual § 1.4 ("still returns
   heuristic suggestions") and § 4.4 did not say what the drawer shows when the
   model is down, and § 8.1 did not describe the initiatives banner.
   manual-test-script § 4.4 had no check for either. All updated. The first
   draft told a tester to run `ollama stop`, which only unloads the model. The
   next call reloads it, so the step would not have taken the model down. It
   now says to stop the `ollama serve` daemon.
5. **`grep-for-siblings`: two more false `source` types.**
   `DraftTeleologyResult` and `BridgeGapsResult` declare
   `"claude" | "openrouter"`. `llm.generate_json` also returns `"ollama"`
   (`services/api/llm.py:215`). Neither route is fail-open (both answer 502),
   so neither hides a failure on screen. Filed as **PB-134**, not fixed here.
6. **The test's `window` stub is a fifth copy.**
   `refresh-session.test.ts`, `backend.test.ts`, `auth-siblings.test.ts` and
   `primary-read-5xx.test.ts` each carry their own. Extracting a shared helper
   means editing four out-of-scope files for a test-only refactor. **Declared,
   not fixed.** Trigger: the next test that needs a browser-window stub
   extracts `lib/testing/window-stub.ts` and migrates all five.

## Pass 2 — findings: 1

1. **Layering: `lib` imported from `components`.** `lib/ai/model-source.ts`
   imported `StatusBannerVariant` from `@/components/shared/status-banner`, the
   only non-test file under `lib/` to import from `@/components`.
   `DraftOutcome.variant` is now `"success" | "info" | "warning"`: the variants
   the function returns. An HTTP failure stays the caller's `error`. That is a
   subset, not a copy of the catalog, and it still assigns to the workspace's
   `BannerState`. `tsc` stays at 37, and all 47 mutations still fire.

## Pass 3 — findings: 0

I re-read the full diff, the design record, both backlog files, the four
docs, and `handoff.md` against every group of `docs/review-levers.md`.

- `load()` resets `gapSource` together with `suggestions`. On the load path,
  `setGapSource` runs after the generation check, so a stale analysis cannot
  label a newer map.
- On an HTTP failure, the last suggestions and their `source` stay together.
  The error banner shows, as before.
- The one comparison against the response-level `"heuristic"` is in
  `model-source.ts`. The two per-item comparisons, in `sortInitiatives` and
  `initiative-card.sourceLabel`, use the other meaning, which is correct.
- `initiatives-workspace` no longer re-derives the reading, and test 12 pins
  that.
- No e2e budget was touched. PB-129 and PB-130 were not touched.
- PB-133 is archived, PB-134 is open, and the counts in `review-levers.md` and
  `handoff.md` match the readings above.

Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one reading of the response-level source (modelWasUnavailable) in one module; the per-item reading named apart (SCORE_CANDIDATE_SOURCE); copy lives beside the reading; initiatives' banner logic moved out of the component rather than duplicated. One declared residue: the fifth test window stub (Pass 1 #6), with a trigger.
Group 2 · Quality / safety            [x] checked — `when-the-fallback-fails`: the API's heuristic fallback is unchanged; on screen, the fallback now reads as a warning/status, never as a result. An HTTP failure still lands in the existing error banner. No new route, write or auth path.
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: the false `"claude" | "openrouter"` declaration replaced by what the API sends (a measured TS2367 cleared, ratchet lowered). `implemented-not-invoked`: test 12 pins that both workspaces call the reading and pass the prop. `docs-match-behaviour`: UserManual §1.4/§4.4/§8.1 and manual-test-script §4.4. Layering fixed in Pass 2. PB-133 archived with evidence; PB-134 opened for the siblings.
Group 4 · Process                     [x] checked — design record written and every path scope-checked before code; readers found by grep, not by the row's line number (which was right: process-service.ts:177); tests shown red before wiring; staged by explicit path; one commit with both trailers. The three pre-session tree entries are not staged.
Group 5 · Intuitive UI                [x] checked — `failure-is-not-a-result`: three renderings — not analysed ("Edit the process map…"), answered-empty ("No gaps found."), unavailable (header "AI unavailable · …", status note, "The rule-based checks found nothing."). The collapsed-by-default drawer carries the signal in its header, so it is not hidden. `keyboard-and-screen-reader-operable`: the note is text with role="status". `matches-the-existing-component-language`: status-warning-* tokens already used by status-banner. No new control, so no-double-submit / irreversible n/a.
Group 6 · Signal integrity            [x] checked — 47 mutations, all fired, each confirmed by sha256 to change the file and restored to the original hash: 34 test-side, each assertion demanding something false; 13 source-side (reading inverted, service drops source, header badge removed, body note removed, both empty texts reverted, prop not passed, each of the two setGapSource calls removed, old zero-case copy restored, unavailable variant made success, the workspace re-deriving, the score constant wrong). `test-the-contract`: the service test reads a stubbed HTTP reply; the drawer tests render the real component.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change; the service test stubs `window` only so apiFetch takes its client path.

Tests added:           apps/web/lib/ai/model-source.test.ts — twelve: the reading over every value both routes emit; the gap service returns the reply's source; the collapsed header and the open body say "unavailable" (the note a status, above the suggestions); unavailable-and-empty is not "edit the map"; answered-and-empty is "No gaps found." with no note; not-yet-analysed claims neither; four initiative-banner branches; both workspaces wired.
Mutation-checked:      yes — 47, all fired. See Group 6.
Gates run:             2026-12-12 on 163e6d8 + this change.
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              266 pass, 0 fail (254 before; +12)
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              489 passed (489 before; no API file in this commit)
                         tsc 37 (38 before); CI ratchet steps exit 0 (tsc 37/37, eslint 14/543)
                         lint 14 errors, 10 warnings (unchanged)
                         ruff 0.15.20  check: All checks passed!   format --check: 177 files already formatted
                         bash .githooks/process-gate kg check: ✅ 449 files, 195 guardrails, 128 edges (447 / 192 / 128 before; the two new lib/ai files)
                         No browser or e2e run (host memory, PB-130): the drawer is proven by server-rendering
                         the real component; its mount in process-workspace is pinned by a source assertion.
```
