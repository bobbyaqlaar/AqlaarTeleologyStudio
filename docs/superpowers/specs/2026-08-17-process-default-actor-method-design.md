# Process Workspace Default (Actor–Method + BPMN) — Design Spec

**Date:** 2026-08-17  
**Status:** Implemented  
**Backlog:** PB-022 (default Process UX) · PB-033 (Playwright Actor–Method path) — archived 2026-08-17  
**Supersedes (UX entry only):** optional side-link to `/process-model` in prior Actor–Method ship  
**Builds on:** [2026-07-13-actor-method-process-model-design.md](./2026-07-13-actor-method-process-model-design.md)

---

## Goal

Make **one Process workspace** the default product surface for process customization:

1. **Steps** (Actor–Method) is the default interview UI.  
2. **BPMN** remains the **stored** process artefact and is **fully editable**.  
3. Flow is one product (tabs), not two competing apps.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Default entry | Actor–Method **Steps** view |
| Persistence | `process_states.bpmn_xml` is the file of record |
| BPMN edit | Full `bpmn-js` editor (not read-only generated preview) |
| Steps → BPMN | On step/actor/method/order change (and after Seed / Apply fix): regenerate linear BPMN → **write** `process_states.bpmn_xml` |
| BPMN → Steps | After BPMN save: **Refresh steps from diagram** (re-seed from saved XML) so Steps matches storage |
| Classic `/process` | Redirect to unified Process workspace (preserve `?view=bpmn` for deep links) |
| Element meta | Function/system/label tags stay on `process_states.element_meta` (BPMN element ids) |
| Dual Postgres tables | Keep `process_steps` / actors / methods for validation; BPMN XML remains engagement stream process blob |

---

## UX

### Entry points (all → unified Process)

- `ENGAGEMENT_NAV` label: **Process** (drop “(BPMN)”); href → `…/streams/{default}/process` which hosts the unified workspace (or redirect from old process-model URL).
- Engagement stepper, stream grid CTAs, StreamTabs “process” mode, Reality/Review links → same.
- Rename chrome: primary **Steps** | **BPMN diagram**.

### Layout

```
┌─────────────────────────────────────────────────────────┐
│ Process · O2C          [Steps] [BPMN diagram]           │
│ Seed from baseline · Apply & check · (validation banner)│
├─────────────────────────────────────────────────────────┤
│ Steps view (default): step cards, actors, bindings,     │
│   Apply fix actions                                     │
│ BPMN view: editable BpmnEditor on process_states XML    │
│   Save diagram · Refresh steps from diagram             │
└─────────────────────────────────────────────────────────┘
```

### Intuitive rules (copy)

- Steps = structure, actors, dataflow safety.  
- BPMN = diagram you store and can draw freely.  
- Saving BPMN asks / offers **Refresh steps** so validation stays meaningful.  
- Saving Steps always updates the stored BPMN (generated baseline shape).

---

## Technical design

### Routes

| Old | New |
|-----|-----|
| `/streams/[stream]/process` | Unified Process workspace (Steps default) |
| `/streams/[stream]/process-model` | **301/replace** → `…/process` (or `…/process?view=steps`) |
| `?view=bpmn` | Open BPMN tab |

Implementation preference: merge into `process/page.tsx` + one workspace component (evolve `process-model-workspace` or compose both); avoid maintaining two full pages.

### API

| Call | When |
|------|------|
| Existing process-model CRUD / validate / seed | Steps view |
| `GET/PUT /api/v1/process/{eng}/{stream}` | Load/save `bpmn_xml` + meta |
| After step mutations | Generate BPMN (existing generator) → **PUT** process XML (new thin helper or extend seed/validate responses) |
| After BPMN save | Optional `POST …/process-model/…/seed-from-baseline` (or dedicated refresh) using **in-memory/saved** XML as source — today seed reads baseline file; **extend** seed to accept engagement process XML (or “reseed from current BPMN”) |

**Gap to close:** today generated BPMN in process-model view is **not** written to `process_states`. This slice adds write-back. Today seed is from industry baseline file — add **reseed from current engagement BPMN**.

### Sync algorithm

1. **Steps dirty → persist BPMN**  
   `xml = generate_bpmn(stream, steps)` → `processService.saveXml(eng, stream, xml)` (preserve `element_meta` where element ids still exist).

2. **BPMN save**  
   `processService.saveXml` → prompt or auto **Refresh steps from diagram** → seed/import tasks from that XML into `process_steps` (idempotent replace for stream).

3. **Conflicts**  
   Free-form BPMN (gateways, extra tasks) may not round-trip 1:1 into Actor–Method. UI shows warning: “Diagram has structures Steps cannot represent; refresh will import tasks only.” Validation may need re-bind.

---

## PB-033 — Playwright

New spec (e.g. `e2e/process-actor-method.spec.ts`):

1. Create engagement → load baseline.  
2. Open Process (nav).  
3. **Seed from baseline** → assert steps appear.  
4. Trigger a validation error path if easy, or **Apply & check** → assert banner.  
5. Apply at least one **Apply fix** (or bind) when errors exist; else skip with seeded valid flow.  
6. Switch to **BPMN** tab → assert editor visible / XML length.  
7. Optional: save BPMN → Refresh steps → still ≥1 step.

Stakeholder 403 on process-model actors may stay in `p0-scope-gates` (API).

---

## Docs

- UserManual: Process section = Steps + BPMN tabs; remove “optional process-model” wording.  
- SPECS frontend table: Process row = unified workspace.  
- DemoScript / consultant e2e: Process → Steps first (tagging scenes can use BPMN tab).  
- Archive PB-022 / PB-033 when done.

---

## Out of scope

- Deleting classic function-tag panels forever (they live on BPMN / process meta).  
- Making `process_steps` the only store without BPMN XML.  
- Full bidirectional gateway/lane round-trip fidelity.  
- PB-021 BPMN drafting agent.

---

## Done when

- [x] All primary Process entry points open Steps by default.  
- [x] `/process-model` redirects to unified Process.  
- [x] Steps changes persist BPMN to `process_states`.  
- [x] BPMN tab edits and saves XML; refresh steps from diagram works.  
- [x] PB-033 Playwright path (`process-actor-method.spec.ts`).  
- [x] UserManual + SPECS updated; PB-022 / PB-033 archived.

---

## Spec self-review

- No TBDs on sync direction (locked above).  
- No contradiction with “BPMN stored + editable”.  
- Scope = cutover UX + write-back + e2e; not full graph isomorphism.  
- Explicit API gap: reseed-from-current-BPMN + generate→PUT.
