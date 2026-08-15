# Hybrid Ask Modes + Web Shared Library (P2)

**Date:** 2026-08-14  
**Status:** Implemented  
**Builds on:** Reality ↔ Objectives co-edit (2026-07-18), Critical review P2 (2026-08-14)

## Summary

One **Ask engine** powers consultant↔stakeholder show-and-tell on **Workshop** (live) and **Reality** (prep/async). Three **presentations** of the same prompts — Prompt rail (default), Focus wizard, Discuss chat — so the right chrome fits the moment. Ship alongside the P2 shared web library so stream chips, API fallback, and edit gates stay DRY.

## Decisions (locked)

| Topic | Choice |
|-------|--------|
| Surfaces | Workshop (live) + Reality (prep / async verify) |
| Prompt source | Hybrid: fixed script per artefact + gap-driven queue |
| Apply semantics | Immediate for micro-edits (function / systems / label); staged for big moves (accept options, new steps) |
| Defer | Skip → session Ask queue; Park → parking-lot comment → Review |
| Presentation | Hybrid of all three modes (not three separate products) |
| Shared model | Single `AskSession` / prompt queue; three UI shells |

## 1. Ask model

### Prompt kinds

| Kind | Source | Example |
|------|--------|---------|
| `fixed` | Script keyed by artefact type | Step: “Who owns this?” / “Which system runs it?” |
| `gap` | Derived from Reality diff, untagged steps, unlinked objectives, low unit score | “Sales has 3 untagged steps — pick owner for Develop Proposal” |

Priority: current selection (step/class/objective) → `gap` for that artefact → remaining stream gaps → fixed fallbacks.

### Prompt shape (client)

```ts
type AskPrompt = {
  id: string;
  kind: "fixed" | "gap";
  artefactType: "bpmn_step" | "owl_class" | "teleology_row" | "stream";
  artefactId: string;
  streamType: ValueStreamType;
  question: string;
  answerKind: "function_unit" | "systems" | "label" | "free_text" | "confirm_big_move";
  // For confirm_big_move: payload stays staged until Accept
  suggested?: { functionUnit?: string; systems?: string[]; label?: string };
};
```

### Apply rules

| `answerKind` | On answer | UI feedback |
|--------------|-----------|-------------|
| `function_unit` / `systems` / `label` | PATCH process/ontology immediately (scoped) | Toast “Saved — map updated” + highlight artefact |
| `free_text` | Prefer Park (comment) unless consultant maps to a field | Parking lot / Ask queue |
| `confirm_big_move` | Stage locally; Accept commits (existing DraftActionCard flow) | Staged badge until Accept/Dismiss |

Scope: existing `canEditElement` / `canEditUnit` / `canEditAll`. Out-of-scope → 403 surfaced (no silent mock).

### Defer

| Action | Effect |
|--------|--------|
| **Skip** | Prompt moves to end of session Ask queue (in-memory / `sessionStorage` per engagement+stream); not written to Review |
| **Park** | Creates workshop/process comment (existing parking-lot path) with prompt text + artefact ref; appears in Review |
| **Answer** | Apply per table above; remove from queue |

## 2. Three presentations (same engine)

| Mode | Chrome | Default when |
|------|--------|--------------|
| **Rail** | Map/compare hero + right Ask rail (current prompt, chips, Skip/Park, mini queue) | Always default on Workshop + Reality |
| **Focus** | Full-screen wizard for current queue item; map as small thumbnail / ghost | User taps **Focus**; or auto-offer when ≥5 open gap prompts on stream open |
| **Discuss** | Chat transcript for the selected artefact; chips still answer structured prompts | User taps **Discuss** on a prompt or parked thread |

Mode switch is local UI state (`askMode: "rail" | "focus" | "discuss"`). Changing mode does **not** rebuild the queue.

```
┌─────────────────────────────────────────────────────────┐
│  Workshop / Reality                                     │
│  ┌──────────────────────────┬─────────────────────────┐ │
│  │  Map / 3-pane compare    │  AskRail (default)      │ │
│  │  (show-and-tell)         │  Q · chips · Skip/Park  │ │
│  │                          │  [Focus] [Discuss]      │ │
│  └──────────────────────────┴─────────────────────────┘ │
│  Focus / Discuss overlay or replace rail when chosen    │
└─────────────────────────────────────────────────────────┘
```

## 3. Surface-specific behavior

### Workshop (live)

- Keep slide deck; Ask rail overlays / sits beside Step/Ontology/Teleology slides.
- Answering a tag refreshes the open slide’s meta immediately (reuse existing PATCH + local state).
- Parking lot panel stays; Park from Ask writes into the same comment list.
- Presenter keyboard: existing prev/next; `A` focuses Ask rail; Esc leaves Focus/Discuss.

### Reality (prep / async)

- Three panes stay primary; Ask rail drives attention (select step/objective from prompt).
- Gap prompts prefer Reality diff + alignment unit scores (already on `RealityReport`).
- No slide deck; Focus mode uses compare thumbnail instead of slide thumb.

## 4. P2 shared web library (same delivery)

| ID | Change |
|----|--------|
| 14 | `parseValueStreamId` beside `VALUE_STREAM_ORDER`; remove 4× `STREAM_IDS` |
| 15 | Ontology service → `apiFetch`; alias/remove `OntologyApiError` |
| 16 | `withApiFallback(fn, { treatAsOffline })` — mock only on network/5xx; surface 403/401 |
| 17 | Move `lib/mock/services/*` → `lib/services/*` (re-exports OK for short term) |
| 18 | `StreamChipBar` — teleology, alignment, reality (+ optional link mode for StreamTabs later) |
| 19 | `DraftActionCard` — initiatives + solution options |
| 20 | Keep GoalLink + ObjectivesContextPanel separate (complementary); optional shared props later — **out of merge for this wave** |
| 21 | `formatDateTime` in `lib/format`; connectors / audit / comments |
| 22 | Prefer `canEditAll` / `canEditElement` on Ask + touched workspaces; document `canEdit` alias |

Ask UI components live under `components/ask/` (`ask-rail.tsx`, `ask-focus.tsx`, `ask-discuss.tsx`, `use-ask-session.ts`).

## 5. Out of scope

- New backend Ask persistence table (session queue is client-side; Park uses comments)
- LLM-generated freeform interview scripts (gap heuristics + fixed copy only in v1)
- Replacing Workshop slides entirely
- Actor–Method as default process UX (PB-022)

## 6. Success criteria

1. Consultant can run a stream in Workshop: Ask rail tags a step → map updates without leaving slide.
2. Stakeholder out-of-scope answer → visible error, no mock overwrite.
3. Skip then Focus walks remaining queue; Park appears in parking lot / Review.
4. Reality Ask highlights the same step in the Reality pane when answering.
5. Mode switch Rail ↔ Focus ↔ Discuss preserves queue position.
6. P2 DRY items 14–19, 21–22 landed; no duplicate `STREAM_IDS` blocks.

## 7. Implementation order (for plan)

1. P2 shared libs (parse stream, apiFetch ontology, withApiFallback, StreamChipBar, DraftActionCard, formatDateTime, service rename)
2. `useAskSession` + fixed/gap prompt builders from Reality/process state
3. AskRail on Workshop + Reality
4. Focus + Discuss shells
5. E2E: answer saves; skip/park; mode switch

---

**Review checklist for approver:** decisions table · three-mode hybrid rule · apply/defer semantics · P2 scope · out-of-scope list.
