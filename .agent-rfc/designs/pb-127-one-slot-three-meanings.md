---
status: active
scope:
  - services/api/fuseki_client.py
  - services/api/models.py
  - services/api/tests/test_seed_pairing.py
  - apps/web/lib/types/index.ts
  - apps/web/lib/ontology/action-outcome.ts
  - apps/web/lib/ontology/action-outcome.test.ts
  - apps/web/lib/ontology/seed-promotion.ts
  - apps/web/lib/ontology/seed-promotion.test.ts
  - apps/web/components/ontology/ontology-workspace.tsx
  - apps/web/components/ontology/thesaurus-panel.tsx
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
---
# PB-127 — one banner slot for three kinds of news, and a Demote that guesses

## Problem

Three defects on the ontology screen, all of them `ambiguous-signals`, filed
together because they are the same mistake: a control or a message that says
one thing when it knows another, or nothing.

**1 — one slot, two authors.** `ontology-workspace.tsx:124` keeps a single
`banner`, and `:711-717` renders it once. Everything the consultant does writes
there through `showNeutralStatus` / `showSuccessStatus` / `showWarningStatus`
(`:135-145`), and so does a job the consultant did not start: `loadData`'s
`draftSettled` handler writes `Link draft failed: …` (`:198-203`) up to ~25
seconds after the page settles, and PB-124's local model made that window wide
rather than instant. So `Promoted seed for …` can be replaced by a background
failure, or replace one. It has already made a spec fail while the promote had
in fact succeeded — the reason `e2e/seed-promote.spec.ts:72-78` asserts the
Demote control instead of the toast, with a comment saying so. Declared in the
2026-12-10 handoff § 5.4 and unowned until now.

**2 — Demote guesses which concept it is talking about.**
`thesaurus-panel.tsx:133` computes

    const showDemote = promotable && equivalentSeeds.length > 0;

for **every** mapped concept of the selected class. `equivalentSeeds` is a
property of the **class**, not of the concept, so one promoted concept turns
`Demote` on for every promotable concept the class has and `Promote` off for
all of them. Clicking that `Demote` sends the row's own concept URI, so the
server demotes a concept that was never promoted, or 404s. The panel cannot fix
this alone, which is why it was written this way: it holds concept URIs
(`http://ots.local/thesaurus/schema/Order`) and seed IRIs
(`https://schema.org/Order`), and the mapping between them lives in the
thesaurus graphs, on the server.

Nothing today reports it. Measured: `equivalentSeeds` has exactly one consumer
in the whole web app (`thesaurus-panel.tsx:104`, read at `:133`) and is
produced in two places in the API (`fuseki_client.py:481-482` from
`owl:equivalentClass`, and `enrich_equivalent_seeds` at `:797-829`).

**3 — seven quick writes still cannot report a non-answer.** PB-125 gave the
four thesaurus actions a deadline notice and gave every guard in the file a
word, but only those four got the notice. `handleApplyBpmnLink`,
`handleApplyConceptMapping`, `handleSaveClass`, `handleValidateStream`,
`handleGoalLink`, `handleLink` and `handleUnlink` are the same shape against
the same API — PB-125's measurements (a promote answered `000` after 120.1s
under contention, and 3.0s idle) are measurements of that API, not of one
route — and each of them still renders an unanswered request as a disabled
control and no message.

## Approach

**A — the server says which concept is promoted.
`fuseki_client.py`, `models.py`, `lib/types/index.ts`.**

`enrich_equivalent_seeds` already resolves every mapped concept to its seed IRI
and caches the pairing (`concept_cache`, `:813-826`) — and then throws it away,
keeping only the flat seed list. It will now also set

    item["promotedConcepts"] = [c for c in mappedConcepts if resolve(c) in equivalentSeeds]

so the answer to "is THIS concept promoted?" comes from the one place that can
answer it. The definition is the one `demote_seed` already implements in
reverse (`:747-766`: it deletes `class owl:equivalentClass seed` for the seed
that concept resolves to), so the field is a projection of existing state and
cannot drift from it.

The field is set for every class on every path through that function,
**including its two early returns** (no seeds graph, or an empty one — in both
cases nothing is promoted and the answer is `[]`). A field that is sometimes
absent is a third state nobody asked for.

`OwlClassModel` gains `promoted_concepts: list[str]` with
`alias="promotedConcepts"` and a `default_factory=list`, beside
`equivalent_seeds`; `OwlClass` in `lib/types/index.ts` gains
`promotedConcepts?: string[]`.

**B — the panel asks instead of guessing.
`lib/ontology/seed-promotion.ts` (new) + `thesaurus-panel.tsx`.**

`conceptSeedState(owlClass, conceptUri)` returns one of three values, and the
third is the point:

- `"promoted"` — `promotedConcepts` contains it. Show `Demote`.
- `"not-promoted"` — `promotedConcepts` is present and does not contain it.
  Show `Promote`.
- `"unknown"` — the class has `equivalentSeeds` but **no** `promotedConcepts`
  at all, which is what an API older than this change returns. Show neither
  control and say the state is unknown.

`"unknown"` exists because the alternative is to guess, and guessing is the
defect. `denied-vs-missing`: "the server did not tell me" is not "no". It is
reachable — `NEXT_PUBLIC_OTS_API_URL` can point at any API — and the panel
renders a labelled badge for it rather than a control that might act on the
wrong concept.

The `equivalentSeeds.length > 0` test is **deleted**, not kept as a fallback: a
fallback here is the bug.

**C — two slots, by author.
`ontology-workspace.tsx`.**

`banner` becomes `actionBanner` — the result of something the consultant just
did — and a second `backgroundBanner` carries news from work they did not
start. The three `show*Status` helpers write the action slot; `draftSettled`'s
`Link draft failed: …` moves to the background slot and is prefixed so its
author is on the screen, not inferred. Both render, both dismiss separately,
and neither can overwrite the other. The existing `AgentTriggerBanner` already
has its own region and is untouched.

**D — the deadline notice covers the quick writes.
`lib/ontology/action-outcome.ts` + `ontology-workspace.tsx`.**

`describeSlowAction(kind, delayMs)` is the four concept actions' convenience
wrapper over a new `describeSlowWork(gerund, delayMs)`, so the seven other
handlers get the same sentence without `OntologyActionKind` growing names for
things that are not concept actions. Each wraps its request in the existing
`runWithSlowNotice` with its own gerund.

**`handleDraftLinksWithAi` is deliberately left out, and this is the
measurement that decides it.** On this machine that call took **195.3s** for
one engagement under PB-124's local model. An 8-second notice would fire on
every single use — noise, not signal — and a 200-second one would be a number
invented to match one run on one machine. It already has its own in-flight
state (`draftingLinks`). Naming a deadline for model-backed work needs the
latency data PB-103's tracing slice would produce; until then it gets no
notice, and the design says so rather than picking a number.

## Pillars

- P1 applies — this record, scope-checked with `pg._any(path, pg.design_scope(text))` for every path before any edit; it names three defects that were declared in PB-125's review and the 2026-12-10 handoff, not new discoveries invented here.
- P2 applies — half A adds no query and no route: it emits a pairing `enrich_equivalent_seeds` already computes. Half B is one new pure module and the deletion of one expression. Half D reuses `runWithSlowNotice` and generalises one sentence rather than adding a second. No package added.
- P3 gap — PB-103. None of these paths emits a span, which is also why half D cannot name a deadline for the AI draft: there is no latency data to pick one from, only a stopwatch reading.
- P4 applies — `test_seed_pairing.py` and `seed-promotion.test.ts` are written to fail first, both readings recorded; `action-outcome.test.ts` gains assertions for the generalised sentence. Every assertion in all three is mutated and each mutation confirmed to have changed the file before the run.
- P7 applies — Pydantic V2 `Field(default_factory=list, alias=...)` beside the model's existing fields, `async def` untouched on the API side; `"use client"` components stay so, no `any`, `React.ReactNode` returns, and no hex or oklch literal (`lib/nested-honesty.test.ts:44-52` pins the panel, `lib/shell-type.test.ts:61-66` pins both files).
- P8 n/a — emits no telemetry and reads no `OTEL_EXPORTER_OTLP_*`.
- P9 n/a — adds no orchestration.
- P10 n/a — calls no LLM. The one handler that does is the one left out of half D, for the reason stated.
- P11 applies — `promotedConcepts` is built from concept URIs already stored in the graph and is compared by equality only; nothing from it is interpolated into SPARQL. On the web side it is rendered as text in a `Badge`, never as HTML.
- P12 n/a — touches no credential.
- P13 applies — no check, threshold or allowlist gets weaker. The `length > 0` guess is replaced by an answer from the only component that has one, and the case where there is no answer becomes a visible third state instead of a silent default.
- P14 applies — `services/api/tests/test_seed_vocab.py` asserts `classes[0]["equivalentSeeds"]` on the dict `_classes_from_bindings` builds; adding a key does not disturb it and the review records that it still passes. `apps/web/ci-baseline.json` is a count ratchet and the review records both counts after the change.
- P15 applies — this is the pillar all three defects live in. Every message and control now names its author or its subject: the background slot says the draft failed, the action slot says what the consultant's click did, and `Demote` appears only for a concept the server said is promoted.
- P16 applies — half A's recovery path is the `"unknown"` state: when the server cannot or does not answer, the screen says so and offers no control, rather than falling back to a guess. Half D's is unchanged from PB-125 — the notice fires once, the request keeps running, and whichever way it settles replaces the notice.

## Deviations

none

## Dependencies

none

## Levers

- `ambiguous-signals` — all three: one slot holding two authors' news, one control reading a class-level fact as a concept-level one, and seven controls whose silence means both "working" and "no answer".
- `denied-vs-missing` — the `"unknown"` seed state. A server that did not say is not a server that said no.
- `stale-data-is-labelled` — the same state, rendered as a labelled badge rather than an absent control.
- `failure-is-not-a-result` — half D: an unanswered request becomes a stated result for seven more actions.
- `provenance-and-precedence` — half C: the background slot says who wrote it, and the two slots have no precedence to get wrong because neither can replace the other.
- `single-source-of-truth` — half A: which concept is promoted is answered by the component that holds the thesaurus, once, instead of being inferred twice in the client.
- `test-that-pins-a-defect` — `test_seed_pairing.py` pins the two-concept case that the `length > 0` expression got wrong, so the guess cannot come back as an optimisation.
- `grep-for-siblings` — half D exists because PB-125 fixed four of eleven handlers; the remaining seven are counted here, and the eighth is excluded with its measurement.
- `no-copy-paste` — `describeSlowWork` is the one sentence; `describeSlowAction` becomes a wrapper over it rather than a second copy for non-concept actions.
- `works-at-real-viewport-sizes` — two stacked banners instead of one; both are the existing `StatusBanner`, which already wraps, and the panel's badge replaces a full-width button rather than adding to it.
- `keyboard-and-screen-reader-operable` — the `"unknown"` state is text in a badge, not a disabled control with a title attribute, so it is read out; each banner keeps its own dismiss button.
