# Review — pb-134-false-provider-source

Design: `.agent-rfc/designs/pb-134-false-provider-source.md`

**Files:** `apps/web/lib/ai/model-source.ts`, `apps/web/lib/ai/model-source.test.ts`,
`apps/web/lib/api/agent-service.ts`, `services/api/agents_router.py` (one
comment), `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`,
`docs/BURNDOWN.md`, `docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

Every gated path was checked with `pg._any(path, pg.design_scope(text))` before
its edit; all in scope, no widening. `services/api/llm.py` (out of scope) was
**mutated and restored by hash only** (S1 below) and is not in the diff. A
temporary probe file, `apps/web/lib/zz-pb134-probe.ts`, was created for the
type measurement and deleted; it is not in the diff.

**Next.js guide read** (`apps/web/AGENTS.md`, next@16.2.9):
`node_modules/next/dist/docs/01-app/03-api-reference/05-config/02-typescript.md`
— nothing in it bears on a type-only import between two `lib/` modules; no
component, route or `"use client"` boundary is touched, and `import type`
erases, so `agent-service.ts` ↔ `model-source.ts` is not a runtime cycle.

## Measurements

| What | Reading |
|------|---------|
| `generate_json` under `OTS_LLM_PROVIDER=ollama`, `qwen3:4b`, 1-field schema, 2026-12-20 | `source='ollama'`, 6.8s |
| A temporary reader `switch (r.source) { case "ollama": … }` on `BridgeGapsResult`, old `agent-service.ts` (stashed) | `tsc` 38: `TS2678: Type '"ollama"' is not comparable to type '"claude" \| "openrouter"'` |
| The same reader, new `agent-service.ts` | `tsc` 37 (the ratchet's own count; no error from the probe) |
| `tsc` with no probe, before and after | 37 → 37 |

## Pass 1 — findings: 2

Scope: the whole diff, against every group of `docs/review-levers.md`.

1. **`grep-for-siblings`** (found while checking the design's own claim).
   The design's first draft said every other `source: string` in
   `agent-service.ts` was right because its route also sends `"none"`. Read
   against the routes: true of tags (`agents_router.py:1044`) and
   ontology-links (`:1264`), **false** of `draft-bpmn-edits`
   (`:1586-1689`), which returns `generate_json`'s provider unchanged and 502s
   otherwise. `DraftBpmnEditsResult.source` now takes `ModelProvider` too, the
   test checks it, and the design says so.
2. **`no-redundant-artifacts` / readability.** The new `MODEL_PROVIDERS` block
   was first placed between `MODEL_UNAVAILABLE_SOURCE` and
   `modelWasUnavailable`, splitting PB-133's documented pair. Moved below the
   function.

**Tests and mutations.** Two tests added to `lib/ai/model-source.test.ts`,
red before the fix (`MODEL_PROVIDERS is not iterable`;
`DraftTeleologyResult.source is not ModelProvider`), green after. Nine
mutations, each confirmed by sha256 to change the file, run, and restored to its
original hash:

| Mutation | Fired |
|----------|-------|
| M1 test 13 demands an extra provider (`gemini`) | `not ok 13` |
| M2 test 13 demands four parsed returns | `not ok 13` |
| M3 test 14 demands `source: string` | `not ok 14` |
| M4 test 14 demands the old union be present | `not ok 14` |
| M5 test 14 demands the tags reply (which sends `"none"`) be `ModelProvider` | `not ok 14` |
| S1 `llm.py` renames the `claude` provider to `anthropic` | `not ok 13` |
| S2 `MODEL_PROVIDERS` drops `claude` | `not ok 13` |
| S3 `BridgeGapsResult.source` back to the old union | `not ok 14` |
| S4 `DraftBpmnEditsResult.source` back to `string` | `not ok 14` |

S1 is the drift the test exists for: the API names a provider the web does not.

## Pass 2 — findings: 0

Scope: the whole diff again after Pass 1, all seven groups. Checked: the
`llm.py` parse reads only inside `generate_json` (split at the next top-level
`def`/`class`), so a `"claude"` elsewhere in the file cannot satisfy it; the
three readers of the three replies are unchanged and still compile (the two
`ValueStreamType` errors at `alignment-workspace.tsx:147` and
`teleology-workspace.tsx:297` predate this and are PB-113's); the alignment
banner still interpolates the value as escaped React text; the archive row,
burndown, levers counts and handoff agree with the measurements above; the
Python change is a comment and ruff is clean. Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one web list of provider names (MODEL_PROVIDERS) beside PB-133's reading of model source; three fields use it. The list also lives in llm.py by necessity (two runtimes); the test parses that side (`pin-unremovable-duplicates`).
Group 2 · Quality / safety            [x] checked — no runtime behaviour changes: the API is untouched but for a comment, the routes still 502 when the model is unavailable, and the one banner that shows the value still renders it as text.
Group 3 · Architecture / hygiene      [x] checked — `declared-vs-enforced`: the declaration now matches what the API sends (measured), and a test reads the API's list. `docs-match-behaviour`: agents_router.py:151's comment. PB-134 archived with evidence. Tags / ontology-links / initiatives keep `string`, with the reason in the design.
Group 4 · Process                     [x] checked — design written and scope-checked before code; every reader listed by grep; tests shown red before the fix; staged by explicit path; one commit with both trailers. The three pre-session tree entries are not staged.
Group 5 · Intuitive UI                [x] n/a — no screen, copy or control changes.
Group 6 · Signal integrity            [x] checked — `test-that-cannot-fail`: the parse must find at least three providers; 9 mutations, all fired, all restored by hash. `test-the-contract`: the provider list is checked against the API's source file, not against itself.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or route-access change.

Tests added:           apps/web/lib/ai/model-source.test.ts — two: MODEL_PROVIDERS equals the providers generate_json returns (parsed from services/api/llm.py); DraftTeleologyResult, BridgeGapsResult and DraftBpmnEditsResult declare `source: ModelProvider` and no "claude" | "openrouter" union remains.
Mutation-checked:      yes — 9 (5 test-side, 4 source-side), all fired. See Pass 1.
Fixtures re-pinned:    KG fixture rebuilt; no baseline moved (tsc 37, eslint 14).
Gates run:             2026-12-20 on 7bfc965 + this change.
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              271 pass, 0 fail (269 before; +2)
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              489 passed in 159.80s (489 before; agents_router.py changed by a comment only)
                         tsc 37 (unchanged); lint 14 errors, 10 warnings (unchanged)
                         ruff 0.15.20  check: All checks passed!   format --check: 177 files already formatted
                         bash .githooks/process-gate kg check: ✅ 450 files, 199 guardrails, 128 edges (450 / 197 / 128 before)
                         No browser or e2e run: nothing on screen changes, and the journey cannot finish on this 8 GB host (PB-130).
```
