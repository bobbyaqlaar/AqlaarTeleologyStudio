# Hybrid Ask + P2 Web Library Implementation Plan

> **Status:** Implemented 2026-08-14  
> **Spec:** `docs/superpowers/specs/2026-08-14-hybrid-ask-p2-design.md`

**Goal:** Ship shared web libs (P2) plus one Ask engine with Rail / Focus / Discuss on Workshop and Reality.

**Architecture:** Client `AskSession` builds fixed+gap prompts; three shells share one queue via `AskPanel`. Micro-edits PATCH immediately; Park → comments; Skip → sessionStorage queue.

**Cleanup verified:** no `STREAM_IDS` copies; `lib/mock/services` removed (moved to `lib/services`); ontology uses `apiFetch`; shared `formatDateTime` / `StreamChipBar` / `DraftActionCard` / `withApiFallback`.

## Global Constraints

- No redundant files/docs at end of run (delete or re-export once, remove dead copies).
- No duplicated functions — shared `lib/` / `components/ask/` only.
- Surface 403/401 — never silent mock on auth/scope errors.
- Prefer `canEditAll` / `canEditElement` over legacy `canEdit` on touched UI.
- Do not add Ask backend table; sessionStorage + comments only.
- Do not merge GoalLink into ObjectivesContextPanel this wave.

---

### Task 1: Stream + format + api fallback shared libs

**Files:**
- Modify: `apps/web/lib/constants/value-streams.ts`
- Create: `apps/web/lib/format/datetime.ts`
- Create: `apps/web/lib/api/with-api-fallback.ts`
- Modify: 4 stream pages (remove `STREAM_IDS`)

- [ ] Add `parseValueStreamId(id: string): ValueStreamType | null`
- [ ] Replace STREAM_IDS in stream pages with `parseValueStreamId`
- [ ] Add `formatDateTime(iso: string): string`
- [ ] Add `withApiFallback` (offline only network/5xx/unavailable)

---

### Task 2: Ontology apiFetch + services move

**Files:**
- Modify: `apps/web/lib/api/ontology-service.ts`
- Move: `lib/mock/services/*` → `lib/services/*` with thin re-exports from old path (then delete re-exports if greps clean)

- [ ] Ontology uses `apiFetch` / `BackendApiError`
- [ ] Move hybrid services; update imports; remove duplicate folders

---

### Task 3: StreamChipBar + DraftActionCard

**Files:**
- Create: `apps/web/components/streams/stream-chip-bar.tsx`
- Create: `apps/web/components/shared/draft-action-card.tsx`
- Modify: teleology, alignment, reality workspaces; initiative + solution cards

- [ ] Extract chip bar; wire three workspaces
- [ ] Extract draft card; wire initiative + solution option

---

### Task 4: Ask session engine

**Files:**
- Create: `apps/web/lib/ask/types.ts`
- Create: `apps/web/lib/ask/build-prompts.ts`
- Create: `apps/web/lib/ask/use-ask-session.ts`

- [ ] Types per spec
- [ ] Builder: fixed + gap from reality/process meta
- [ ] Hook: queue, skip, park callback, answer callback, mode, sessionStorage key

---

### Task 5: Ask UI shells

**Files:**
- Create: `components/ask/ask-rail.tsx`, `ask-focus.tsx`, `ask-discuss.tsx`, `ask-answer-controls.tsx`

- [ ] Shared answer controls (function/systems chips)
- [ ] Rail / Focus / Discuss; mode switch preserves queue

---

### Task 6: Wire Workshop + Reality

**Files:**
- Modify: `workshop-workspace.tsx`, `reality-workspace.tsx`

- [ ] Mount Ask; immediate PATCH on micro-answer; toast; highlight
- [ ] Park → existing comment/parking lot
- [ ] Reality: select step from prompt

---

### Task 7: E2E + cleanup

**Files:**
- Create: `apps/web/e2e/ask-show-and-tell.spec.ts`
- Modify: CRITICAL_REVIEW (mark P2 done); spec status Approved/Implemented
- Delete: dead STREAM_IDS, unused re-exports, duplicate format helpers

- [ ] E2E smoke: rail answer + mode switch
- [ ] Grep for duplicates; remove; update review doc

---

## Cleanup checklist (end of run)

1. No `STREAM_IDS` local sets left
2. No `OntologyApiError` separate hierarchy (alias only if needed)
3. No second timestamp formatter
4. `lib/mock/services` either gone or one-line re-exports only
5. Spec + CRITICAL_REVIEW updated; no extra orphan design docs
