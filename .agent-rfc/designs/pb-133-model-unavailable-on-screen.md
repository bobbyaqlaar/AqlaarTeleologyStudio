---
status: active
scope:
  - apps/web/lib/ai/model-source.ts
  - apps/web/lib/ai/model-source.test.ts
  - apps/web/lib/types/index.ts
  - apps/web/lib/services/process-service.ts
  - apps/web/lib/api/agent-service.ts
  - apps/web/components/ai/gap-suggestions-drawer.tsx
  - apps/web/components/process/process-workspace.tsx
  - apps/web/components/initiatives/initiatives-workspace.tsx
  - apps/web/ci-baseline.json
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-133 — the screen cannot tell "the model found no gaps" from "the model failed"

## Problem

PB-131 (`385856c`) gave the API's `source` one meaning per value on both
fail-open model routes: plain `heuristic` = the model produced nothing usable
(the failure is logged); anything else names the model that answered.

- `gaps/analyze` (`services/api/gaps_router.py:252-274`): `heuristic`, or
  `heuristic+llm` / `heuristic+llm(claude)` / `heuristic+ollama`.
- `draft-initiatives` (`services/api/agents_router.py:806-835`): `heuristic`,
  or `heuristic+<provider>` — `heuristic+openrouter`, `heuristic+claude`,
  `heuristic+ollama`. A different spelling from gaps; the one reading that
  holds for both is "exactly `heuristic` means the model did not answer".

**Every web reader of the two responses, found by grep across `apps/web`
(`draft-initiatives`, `draftInitiatives`, `/analyze`, `aiGapService`,
`DraftInitiativesResult`, `AiGapSuggestion`; `e2e/` reads neither):**

| Reader | What it does with `source` | Measured / read |
|--------|----------------------------|-----------------|
| `lib/services/process-service.ts:173-181` `analyzeGaps` | **drops it**: types the reply as `{ suggestions }` and returns `result.suggestions` | read |
| `aiGapService.analyze` / `.analyzeDebounced` | return `AiGapSuggestion[]`, so no caller can see it | read |
| `components/process/process-workspace.tsx:194, 220` | `setSuggestions(result)` only | read |
| `components/ai/gap-suggestions-drawer.tsx` | renders suggestions the same way whatever happened; with zero suggestions it says "Edit the process map to receive live gap suggestions." — before any analysis, after "the model found nothing", and after "the model failed" alike | read |
| `lib/api/agent-service.ts:27-31` `DraftInitiativesResult` | types `source` as `"claude" \| "openrouter"` — **false**: the API never sends either bare value | **measured**: `npx tsc --noEmit` reports `initiatives-workspace.tsx(166,11): TS2367 … '"claude" \| "openrouter"' and '"heuristic"' have no overlap` — one of the ratchet's 38 |
| `components/initiatives/initiatives-workspace.tsx:166-180` | reads it, and does say "AI unavailable" — **except** when the model failed **and** there were no low scores: then "No shared low scores across processes. Nothing new was drafted." at `info`, identical to the model answering with nothing new. The failure branch with candidates is also `success` | read |
| `components/initiatives/initiative-card.tsx:49` `sourceLabel` | per-**item** `source` (`heuristic` = from scores), not the response's. Correct as is | read |

So on the process screen the model's failure is invisible, and on the
initiatives screen it is invisible in exactly the case where nothing else is
shown. `failure-is-not-a-result`, `ambiguous-signals`.

## Approach

**A — one reading, one home: `apps/web/lib/ai/model-source.ts`.**

- `MODEL_UNAVAILABLE_SOURCE = "heuristic"` and
  `modelWasUnavailable(source: string): boolean` — exact match, with a comment
  citing PB-131's contract. Every screen reads it; none re-derives it
  (`one-verdict`).
- `describeGapAnalysisState(source, count)` → the drawer's header note and
  empty-state copy, three-way (`failure-is-not-a-result`):
  - `source === null` (no analysis has returned yet): the existing
    "Edit the process map to receive live gap suggestions.";
  - model answered, zero suggestions: "No gaps found.";
  - model unavailable: a `role="status"` note above the list — "The AI model
    was unavailable, so only the rule-based checks ran." — and, with zero
    suggestions, "The rule-based checks found nothing." instead of the
    edit-prompt.
- `describeInitiativeDraft(result)` → `{ variant, message }` for the
  initiatives banner, moved out of the component so every branch is unit
  tested. Model unavailable is `warning` in both sub-cases, and the zero case
  says the model was unavailable. The model-answered branch keeps today's text.

**B — carry `source` through.** `analyzeGaps` returns
`GapAnalysis { suggestions, source }` (type beside `AiGapSuggestion` in
`lib/types/index.ts`); `analyze` / `analyzeDebounced` return it.
`process-workspace` keeps `gapSource: string | null` next to `suggestions`,
set from the same reply, reset to `null` wherever `suggestions` is reset, and
passed to the drawer as `modelSource`.

**C — the collapsed header says it too.** The drawer is mounted `collapsible`
and starts closed (`process-workspace.tsx:822`), so a note inside the body
would be hidden. The header's count line gets "AI unavailable · " ahead of the
count when the model did not answer.

**D — the type stops lying.** `DraftInitiativesResult.source: string`, with a
comment pointing at `model-source.ts`. This clears one `tsc` error; the
`ci-baseline.json` ratchet is lowered to the measured count in the same
commit (its own `_about` says to). `BridgeGapsResult` has the same false
union, but bridge-gaps answers 502 on failure and is not a fail-open route:
out of this row, named in the review.

**Tests (`lib/ai/model-source.test.ts`, under `npm test`'s glob):**

1. `modelWasUnavailable` over every value both routes emit.
2. `aiGapService.analyze` against a stubbed `fetch` returns the reply's
   `source` (the contract: the response, not the helper).
3. The real `GapSuggestionsDrawer`, rendered with `react-dom/server`
   (probed: it renders under `tsx --test`): unavailable → the note in the
   collapsed header and the open body; answered with zero → "No gaps found."
   and no note; `null` → the edit-prompt and no note.
4. `describeInitiativeDraft` for all four branches.
5. Static: `process-workspace.tsx` passes `modelSource=` to the drawer, and
   `initiatives-workspace.tsx` calls `describeInitiativeDraft` (an
   `implemented-not-invoked` guard — the repo's `readFileSync` pattern).

### Not done

- PB-129, PB-130: owner's call, untouched. No e2e budget moves; no e2e run is
  attempted for this slice (the journey cannot finish on this 8 GB host —
  PB-130), so the screen is proven by rendering the real component.
- `BridgeGapsResult.source`'s false union (see D).

## Pillars

- P1 applies — this record precedes the code; every edited path is checked with `pg._any(path, pg.design_scope(text))` before its edit.
- P2 applies — no new dependency (`react-dom/server` ships with the installed `react-dom`). Searched first: no existing reader of `source` to reuse; `initiative-card.sourceLabel` reads per-item source and stays. KG impact run (empty for an unstaged tree); readers found by grep, listed above.
- P3 gap — PB-103. No new execution path or LLM call; the model call that fails is still span-less, which is what PB-103 owns.
- P4 applies — tests 1–5 written first and shown red; every new assertion mutated to demand something false, plus source-side mutations (source dropped in the service, `modelWasUnavailable` inverted, note removed from header, prop not passed), each confirmed by sha256 before and after, each restored.
- P7 applies — TypeScript strict, no `any`; the drawer is already `"use client"`; next@16.2.9 guide read from `node_modules/next/dist/docs/` per `apps/web/AGENTS.md`; `tsc` and `lint` readings against the ratchet.
- P8 n/a — no telemetry emitted or changed; the API already logs the cause (PB-131).
- P9 n/a — no orchestration.
- P10 n/a — no LLM call added or rerouted.
- P11 n/a — `source` is rendered only through `modelWasUnavailable`'s boolean and fixed copy; the model's text is not newly rendered anywhere (initiatives already interpolates `source` as React text, escaped).
- P12 n/a — no credential touched.
- P13 applies — the `tsc` ratchet goes down, never up; no check, threshold or budget is weakened; `budgets.test.ts` untouched.
- P14 applies — `ci-baseline.json` `tsc_errors` lowered to the measured count; the KG fixture rebuilt if it moves; review-levers repo-gate counts updated to the new readings.
- P15 applies — the point of the row: "did not run" (`null`), "ran, model answered, nothing found", and "model unavailable" render three different ways, on both screens.
- P16 applies — the fallback itself is the API's (heuristics); on screen, a model failure now lands in a visible `warning`/status note instead of reading as a result. An HTTP failure still goes to the existing error banner, unchanged.

## Deviations

none

## Dependencies

none

## Levers

- `failure-is-not-a-result` — three renderings for empty / unavailable / zero in the drawer and the initiatives banner.
- `ambiguous-signals` — "no gaps" and "model failed" stop sharing a string.
- `one-verdict` / `one-catalog` — `modelWasUnavailable` in `lib/ai/model-source.ts` is the only place `"heuristic"` is compared for a response-level source.
- `test-the-contract` — the service test reads the HTTP reply, the drawer test renders the real component.
- `implemented-not-invoked` — static check that both workspaces call the new reading.
- `grep-for-siblings` — every reader of both responses listed; `BridgeGapsResult` named and left.
- `declared-vs-enforced` — the false `"claude" | "openrouter"` declaration is replaced by what the API sends.
- `docs-match-behaviour` — UserManual § 1.4 / § 4.4 and manual-test-script § 4.4 say what the drawer shows.
- `keyboard-and-screen-reader-operable` — the note is `role="status"`, text not icon-only.
- `matches-the-existing-component-language` — the note uses the drawer's existing warning tokens (`status-warning-*`).
