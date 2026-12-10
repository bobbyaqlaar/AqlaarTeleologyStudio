---
status: active
scope:
  - services/api/fuseki_client.py
  - services/api/tests/test_thesaurus_resolve.py
  - apps/web/components/ontology/ontology-workspace.tsx
  - apps/web/components/ontology/thesaurus-panel.tsx
  - apps/web/lib/ontology/action-outcome.ts
  - apps/web/lib/ontology/action-outcome.test.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
---
# PB-125 — Promote to engagement seeds can do nothing, silently

## Problem

`e2e/seed-promote.spec.ts` fails: the consultant maps a class to a Schema.org
concept, clicks **Promote to engagement seeds**, and nothing happens — no
Demote control, no seed on the server, and no message of any kind.

**The backlog row's stated mechanism is wrong, and this record corrects it.**
PB-125 was filed against the early return at
`components/ontology/ontology-workspace.tsx:377-379` (`if (!selectedClass ||
!canEditAll) return;`), the one exit from that handler that sets no banner. The
Playwright trace of a reproduced failure disproves it. Measured 2026-12-10 on a
re-run of the spec (`trace.zip` → `0-trace.network`):

| started | status | request |
|---------|--------|---------|
| 13:43:23.619 | **-1** | `POST http://localhost:8000/api/v1/agents/eng-ac2e22f5/o2c/draft-ontology-links` |
| 13:43:26.192 | 200 | `POST .../o2c/concept-mapping` |
| 13:43:27.430 | **-1** | `POST .../o2c/seeds/promote` |

Status `-1` is Playwright for *never completed*. **The promote request was
sent** — so the handler ran past that guard, and the early return is not what
happened. The guard is still silent and this record fixes that too, but as an
honesty fix, not as the cause.

What the request was waiting for, measured directly:

1. **`seeds/promote` really does hang.** Against the same stack with no browser,
   `curl -X POST .../seeds/promote` returned `000` after **120.1s**, and a
   second call `000` after **100.0s**. Both were aborted by the client, not
   answered by the server. Idle and warm, the same call answers **200 in 3.0s**.
2. **Nothing in the path is broken.** Every step run out-of-process against the
   same Fuseki succeeds and is fast: `_class_has_concept_mapping` 0.20s,
   `resolve_concept_exact_match` → `('https://schema.org/Order', 'Order')` 1.03s,
   `promote_seed` 0.87s, `fetch_class` 0.13s, `enrich_equivalent_seeds` 1.07s.
   The writes from the hung runs **did land** — the seeds graph held
   `https://schema.org/Order` before any probe wrote it.
3. **The path pays ~13 MB to read 1 KB.** `resolve_concept_exact_match`
   (`services/api/fuseki_client.py:622-651`) loops over **all 17** thesauri in
   `sorted()` order and calls `ensure_thesaurus_loaded` on each until one
   answers. `schema` sorts **16th**, so promoting a Schema.org concept first
   uploads `alignments`, `apqc`, eleven `apqc_*` variants, `dc` and `etom` —
   **12.9 MB of TTL** — to answer a lookup in a **1,091-byte** graph. Measured
   with every thesaurus graph dropped: cold **7.4s**, warm **2.1s**. Each of
   those uploads is an `httpx` PUT with a **60-second** ceiling
   (`fuseki_client.py:155`) and the loop has no overall deadline, so the request's
   worst case is minutes — which is how a 120-second non-answer happens without
   anything being broken.
4. **It degrades under a concurrent local model.** With one
   `draft-ontology-links` in flight (PB-124's local model: **195.3s** for this
   engagement), the same warm promote took **12.1s / 5.8s / 6.5s** instead of
   3.0s, and plain `GET /engagements` went from 1.3s to 1.9–3.6s. The hosted
   model used to fail in milliseconds, so this window never opened before
   PB-124.
5. **The screen cannot say any of this.** `handlePromoteSeed` sets
   `setLinking(true)` and then has exactly two ways to speak — the `try`'s
   `showNeutralStatus` and the `catch`'s `showWarningStatus`. A request that
   never settles reaches neither. `ontologyService` sets no deadline, so the
   button stays `disabled={mapping}` with its original label for as long as the
   server stays quiet. "Clicked, nothing happened, nothing said so" is the
   accurate description of a **slow** server, not of a wrong branch.

So the measured cause is a slow server path plus a UI whose only way to report
an unanswered request is silence. The backlog row is corrected, not archived
under its original wording.

**Found while reading, declared not fixed.** `alignments.ttl` carries 30
curated `skos:exactMatch` triples and **zero** `a skos:Concept` declarations,
while `resolve_concept_exact_match`'s query requires `{concept} a skos:Concept`
in the same graph. That graph can therefore never satisfy the query: those 30
alignments are unreachable through this path, and scanning `alignments` first
buys nothing. Which seed an APQC concept should promote to is a product
decision, so this becomes a new backlog row rather than a change here.

## Approach

Two halves, one for each measured half of the defect.

**A — stop scanning. `services/api/fuseki_client.py`.** A concept URI already
names its framework: every concept in `data/thesaurus` is
`http://ots.local/thesaurus/<framework>/<local>`. Add
`framework_from_concept_uri(concept_uri)`, which returns that segment when it is
one of `list_thesauri()` and `None` otherwise, and have
`resolve_concept_exact_match` try that one graph first, falling back to the
existing full scan when the URI names no known framework or that graph does not
answer. The fallback is kept, so no concept that resolves today stops resolving.

This is behaviour-preserving on the shipped data, and that is checkable rather
than assumed: across all 17 TTLs **no graph declares another framework's
concept** as a `skos:Concept` (0 cross-framework declarations over 29,480
declarations). A test pins it, so the shortcut cannot start lying if the data
changes.

**B — the action can no longer end in silence.
`apps/web/lib/ontology/action-outcome.ts` (new, pure) +
`ontology-workspace.tsx` + `thesaurus-panel.tsx`.**

- `runWithSlowNotice` runs the request and, if it has not settled by
  `ONTOLOGY_SLOW_ACTION_MS` (8s), calls `onSlow` **once**; the notice is
  cancelled the moment the request settles, either way. Timer functions are
  injected, so it is unit-testable with no clock.
- `describePendingAction` / `describeSlowAction` / `describeActionFailure` own
  the four actions' wording in one place. The slow notice names the action and
  says what is and is not known — that the server has not answered and the write
  may still land — rather than claiming failure, because the measurements show
  these requests usually **do** complete.
- `ontology-workspace.tsx` routes map, unmap, promote and demote through one
  `runClassAction` helper, so no exit is silent: the guard exits say why they
  refused, the success exit and the failure exit are unchanged, and the
  8-second mark now speaks.
- `thesaurus-panel.tsx` shows which concept's control is in flight
  (`Promoting…` with the spinner already imported there), so a slow promote
  looks like a slow promote instead of a dead button.

**Not in this change, deliberately.** `thesaurus-panel.tsx:117` computes
`showDemote = promotable && equivalentSeeds.length > 0` for **every** mapped
concept, so one seeded concept shows `Demote` on all of a class's promotable
rows. It is a real `ambiguous-signals` defect, but the panel cannot fix it: it
holds concept URIs (`…/thesaurus/schema/Order`) and seed IRIs
(`https://schema.org/Order`), and only the server knows which pairs with which.
Fixing it means the API returning the pairing, which changes `OwlClassModel` and
every consumer. Declared as a backlog row, left alone here.

The e2e spec is **not** touched: it must pass unweakened or stay red.

## Pillars

- P1 applies — this record, scope-checked with `pg._any(path, pg.design_scope(text))`; written after the diagnosis above and before any edit.
- P2 applies — reuses what exists: `list_thesauri`/`thesaurus_graph_uri` for half A, the panel's own `Loader2` and `Button` for half B, `node:test` + `node:assert` for the web test and `asyncio.run` for the Python one. No package added; the fallback scan is kept rather than replaced.
- P3 gap — PB-103. Neither `seeds/promote` nor the thesaurus resolve emits a span today, so "promote took 120s" is invisible to anything but a stopwatch. This change makes the 8-second mark visible to the **user**; making it visible to **operators** needs the tracing slice.
- P4 applies — `action-outcome.test.ts` and `test_thesaurus_resolve.py` are written to fail first, both readings recorded in the review; every assertion in both is mutated and each mutation confirmed to have changed the file before the run.
- P7 applies — Python side stays `async def` with `httpx`, no new sync call in an async handler; web side is a `"use client"` component, no `any`, `React.ReactNode` returns, and no hex/oklch literal (`lib/nested-honesty.test.ts:44-52` and `lib/shell-type.test.ts:61-66` pin both files).
- P8 n/a — emits no telemetry; adds no exporter and reads no `OTEL_EXPORTER_OTLP_*`.
- P9 n/a — adds no orchestration; one request, one handler.
- P10 gap — PB-103. The change calls no LLM, but it is provoked by one: the contention that makes promote slow is `draft-ontology-links`, which calls the model directly rather than through a gateway that could bound or queue it.
- P11 applies — the thesaurus concept URI is attacker-irrelevant here but is still untrusted input to a SPARQL string. `framework_from_concept_uri` returns a framework only when it is already a member of `list_thesauri()` (the on-disk TTL stems), so nothing derived from the URI reaches a query uninterpolated; the URI itself keeps going through the existing `_iri`.
- P12 n/a — touches no credential; Fuseki's come from `credentials.required` as before.
- P13 applies — no check, threshold or allowlist gets weaker. The full scan is kept as the fallback, and the shortcut's one assumption (a concept is declared only in the graph its URI names) is proven over the data by a test rather than asserted in prose.
- P14 applies — makes no baseline or golden stale. `apps/web/ci-baseline.json` is a ratchet on counts; the review records both counts after the change. The new Python test reads `data/thesaurus/*.ttl` as its fixture, so it fails if that data stops matching the shortcut.
- P15 applies — this is the pillar the defect lives in. Every new message says which action and what is known: the slow notice says the server has not answered and the write may still have landed, never "failed"; the guard exits say what is missing instead of returning nothing.
- P16 applies — `runWithSlowNotice` has one recovery path and it is stated: the notice fires once, the request keeps running, and whichever way it settles replaces the notice with the real outcome. Half A's fallback is the existing scan; when the shortcut graph does not answer, control goes to the loop that answers today.

## Deviations

none

## Dependencies

none

## Levers

- `failure-is-not-a-result` — a request that never answers currently renders as a disabled button and no message, which reads as "nothing to report". The 8-second notice makes the non-answer a stated result.
- `early-exit-keeps-the-record` — the four handlers' guard exits return without a word. They are not the measured cause, and they are fixed anyway.
- `ambiguous-signals` — one banner slot carries both "your action worked" and "a background job failed" (handoff § 5.4). This change does not merge the slots, but it stops adding a third meaning, silence, to the same slot. The per-concept `showDemote` collision is declared above and filed.
- `failure-mode-visibility` — the slow path had no visible mode at all; now it has one, named per action.
- `no-double-submit` — the control stays `disabled` while in flight; the new pending label does not re-enable it.
- `test-that-pins-a-defect` — `test_thesaurus_resolve.py` pins the cross-framework invariant the shortcut rests on, and counts the graphs the resolve touches, so a return to the 17-graph scan fails a test rather than a stopwatch.
- `fixture-truth` — the Python test reads the real `data/thesaurus` TTLs, not a hand-written stub, so it cannot pass against data that no longer holds.
- `use-existing-apis` — half A adds no new route and no new client call; the shortcut is internal to `resolve_concept_exact_match`.
- `matches-the-existing-component-language` — the pending label uses the panel's existing `Loader2` + `Button` idiom and semantic tokens, no new control.
- `keyboard-and-screen-reader-operable` — the pending state changes the button's text, not only an icon, so it is announced; the banner is the existing live region.
