---
status: active
scope:
  - apps/web/lib/ai/model-source.ts
  - apps/web/lib/ai/model-source.test.ts
  - apps/web/lib/api/agent-service.ts
  - services/api/agents_router.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-134 — two drafting replies declare a `source` the API does not send

## Problem

`apps/web/lib/api/agent-service.ts` types `DraftTeleologyResult.source` and
`BridgeGapsResult.source` as `"claude" | "openrouter"`. Both routes
(`services/api/agents_router.py` `draft-teleology`, `bridge-gaps`) return
`generate_json`'s second value unchanged, and `generate_json`
(`services/api/llm.py:206-226`) returns `"ollama"`, `"openrouter"` or
`"claude"`.

**Measured** 2026-12-20: `generate_json` under `OTS_LLM_PROVIDER=ollama`
(`qwen3:4b`, a 1-field schema) returned `source='ollama'`, in 6.8s. So the type
leaves out a value the test suites' own provider sends on every call.

Every reader, by grep across `apps/web` (`DraftTeleologyResult`,
`BridgeGapsResult`, `draftTeleology`, `bridgeGaps`, `draft-teleology`,
`bridge-gaps`) and `services/api/tests`:

| Reader | What it does with `source` |
|--------|----------------------------|
| `components/teleology/teleology-workspace.tsx:295` | ignores it |
| `components/alignment/alignment-workspace.tsx:147-160` | interpolates it as text into the success banner: `(ollama)` renders correctly today |
| `e2e/lib/demo-recording-flow.ts:350` | clicks "Bridge gaps with AI"; reads no reply |
| `services/api/tests` | no test reads either route's `source` |

**Sibling, found by reading every `source` field in `agent-service.ts` against
its route:** `DraftBpmnEditsResult.source` is typed `string`, and its route
(`draft-bpmn-edits`, `agents_router.py:1586-1689`) also returns
`generate_json`'s provider unchanged, never `"none"`. Not false, but it is the
same value as the two above, so it gets the same type. Its one reader,
`process-workspace.tsx:317`, does not read `source`.

Both routes answer **502** on `LlmUnavailable`, so neither is fail-open and
nothing is hidden on screen. The defect is a declaration that lies
(`declared-vs-enforced`): the next reader to `switch` on it gets no `ollama`
case and `tsc` tells them the branch is unreachable. `tsc` reads **37** with no
error on either `source` line (the two errors in those workspaces are a
`string` → `ValueStreamType` argument, PB-113's). The Python model says the
same false thing: `DraftResultModel.source: str  # claude | openrouter`
(`agents_router.py:151`).

## Approach

1. **One home for the provider names on the web: `lib/ai/model-source.ts`**,
   which PB-133 made "the only place the web reads" model `source`:
   `export const MODEL_PROVIDERS = ["ollama", "openrouter", "claude"] as const`
   and `export type ModelProvider = (typeof MODEL_PROVIDERS)[number]`. A
   runtime list, not only a type, so a test can compare it with the API.
2. **`agent-service.ts`** — both `source` fields become `ModelProvider`, and so
   does `DraftBpmnEditsResult.source` (sibling below),
   imported with `import type` (model-source already imports a type from
   agent-service; type-only imports erase, so no runtime cycle).
3. **`agents_router.py:151`** — the comment names the three values and where
   they come from. Comment only; the model stays `str` (making it a `Literal`
   changes the OpenAPI schema of two routes, which is not this row).
4. **Tests, in `lib/ai/model-source.test.ts`** (under `npm test`'s glob):
   - `MODEL_PROVIDERS` equals the set of providers `generate_json` returns,
     **parsed from `services/api/llm.py`** — every `return await _<x>_json(…),
     "<name>"` inside `generate_json`; fails if it parses fewer than three
     (`pin-unremovable-duplicates`, `test-that-cannot-fail`);
   - static: the bodies of `DraftTeleologyResult`, `BridgeGapsResult` and
     `DraftBpmnEditsResult` in `agent-service.ts` declare
     `source: ModelProvider;`, and no
     `"claude" | "openrouter"` union is left anywhere in that file.

The type is not consulted at runtime, so the test is on the declaration's two
ends: the API's list, and the two fields that must use it.

### Not done

- `DraftProcessTagsResult.source` and `DraftOntologyLinksResult.source` stay
  `string`: those routes also send `"none"` when they skip the model
  (`agents_router.py:1044, 1264`; `run_due` reads it at `:1765`).
  `DraftInitiativesResult.source` is `heuristic` / `heuristic+<provider>`
  (PB-133) and stays `string`.
- The two `ValueStreamType` `tsc` errors at the two call sites: PB-113.

## Pillars

- P1 applies — this record precedes the code; every edited path is checked with `pg._any(path, pg.design_scope(text))` before its edit.
- P2 applies — no new dependency; extends PB-133's `lib/ai/model-source.ts` rather than adding a module. Readers found by grep (table above); KG impact run on the staged tree.
- P3 gap — PB-103. No new execution path or LLM call; the model calls these routes make are still span-less, which PB-103 owns.
- P4 applies — tests written first and shown red (no `MODEL_PROVIDERS` export; the two fields still the false union); every new assertion mutated to demand something false; source-side mutations: a provider added to `llm.py`, one dropped from `MODEL_PROVIDERS`, one field reverted to the old union. Each mutation confirmed by sha256 before and after, then restored.
- P7 applies — TypeScript strict, no `any`, `import type` for the type-only import; no component or `"use client"` boundary touched; next@16.2.9 guide read; `tsc` and `lint` readings against the ratchet. Python: a comment only; ruff check and format.
- P8 n/a — no telemetry emitted or changed.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call added or rerouted.
- P11 n/a — `source` is still rendered only as React text in one banner, escaped; nothing newly rendered.
- P12 n/a — no credential touched.
- P13 applies — no check, threshold or budget weakened; the `tsc` ratchet stays 37 or falls.
- P14 applies — the KG fixture rebuilt and committed if it moves; review-levers repo-gate counts updated to the new readings.
- P15 n/a — no new result or message; both routes keep answering 502 when the model is unavailable.
- P16 n/a — no fallback or repair path; the routes have none, by design.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the declared type becomes what the API sends, and a test reads the API's list.
- `one-catalog` / `single-source-of-truth` — one web home for provider names (`lib/ai/model-source.ts`), next to the reading of model `source` PB-133 put there.
- `pin-unremovable-duplicates` — the list exists in Python and TypeScript by necessity; the test parses `llm.py`.
- `test-that-cannot-fail` — the parse must find at least three providers.
- `grep-for-siblings` — every `source` field in `agent-service.ts` checked against its route: `DraftBpmnEditsResult` gets the same type; tags and ontology-links stay `string` because their routes also send `"none"`; the Python comment fixed.
- `docs-match-behaviour` — `agents_router.py:151`'s comment.
