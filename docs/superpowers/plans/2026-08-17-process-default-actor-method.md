# Process Default Actor–Method + BPMN — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Unified Process workspace — Steps default, BPMN stored+editable, cutover nav, Playwright PB-033.

**Architecture:** Merge Actor–Method UI into `/process`; write generated BPMN to `process_states`; BPMN tab uses real editor + save; reseed-from-current-BPMN; redirect `/process-model`.

**Tech Stack:** Next.js, FastAPI, Playwright, existing process + process-model APIs.

**Spec:** `docs/superpowers/specs/2026-08-17-process-default-actor-method-design.md`

## Global Constraints

- `process_states.bpmn_xml` remains file of record.
- Steps changes must persist BPMN via generate → PUT process.
- BPMN tab must be editable (not read-only preview).
- Preserve `element_meta` where task ids still match.

---

## File map

| File | Role |
|------|------|
| `services/api/process_model_router.py` | Add persist BPMN after mutations; `seed-from-process` (current XML) |
| `services/api/process_router.py` | Already PUT xml — reuse |
| `apps/web/components/process/process-workspace.tsx` | Host Steps\|BPMN tabs; compose model + classic meta panels as needed |
| `apps/web/components/process-model/process-model-workspace.tsx` | Evolve or embed; BPMN editable + save + refresh steps |
| `apps/web/app/.../process/page.tsx` | Unified entry |
| `apps/web/app/.../process-model/page.tsx` | Redirect to `/process` |
| `apps/web/lib/constants/navigation.ts` | Label "Process" |
| `apps/web/lib/api/process-model-service.ts` | New seed-from-process; after-mutation refresh |
| `apps/web/e2e/process-actor-method.spec.ts` | PB-033 |
| Docs + backlog archive | UserManual, SPECS, Demo e2e paths, PB-022/033 |

---

### Task 1: API — persist generated BPMN + seed from current process XML

**Files:** `process_model_router.py`, optionally small helper

- [ ] Add `_persist_generated_bpmn(session, engagement_id, stream_type)` that builds steps list, `generate_bpmn`, writes `ProcessStateRow.bpmn_xml` (create state if missing; keep `element_meta`).
- [ ] Call it after seed-from-baseline, step create/update/delete/reorder, and successful Apply-fix paths that change steps.
- [ ] Add `POST /{eng}/{stream}/seed-from-process` — same as seed-from-baseline but parse tasks from current `process_states.bpmn_xml` (reuse `_parse_baseline_tasks` / extract_tasks).
- [ ] Smoke: manual or unit — seed → state bpmn_xml non-empty.

### Task 2: Unified Process UI

**Files:** process page, process-workspace, process-model-workspace, navigation, process-model page redirect

- [ ] `process-model/page.tsx` → `redirect(.../process)` (optional `?view=`).
- [ ] Process workspace: tabs **Steps** | **BPMN diagram**; default Steps (`?view=bpmn` opens BPMN).
- [ ] Steps pane = existing ProcessModelWorkspace steps UI (extract or embed).
- [ ] BPMN pane = `BpmnEditor` on `processService.load` XML; Save → `saveXml`; button **Refresh steps from diagram** → `seed-from-process`.
- [ ] After Steps mutations that already hit API, reload BPMN xml from process state (not only generated endpoint).
- [ ] Nav label **Process**; remove primary link that only went to old classic-only chrome OR keep classic tagging in BPMN tab via existing FunctionTagPanel if still needed.
- [ ] Update StreamTabs / stepper / any hard-coded process-model hrefs.

### Task 3: PB-033 Playwright

**Files:** `apps/web/e2e/process-actor-method.spec.ts` (+ helpers if needed)

- [ ] Create eng → load baseline → goto Process.
- [ ] Seed from baseline → expect step UI.
- [ ] Apply & check → expect validation banner or valid state.
- [ ] Switch BPMN tab → editor / diagram present.
- [ ] (Optional) Refresh steps still shows steps.

### Task 4: Docs + archive

- [ ] UserManual Process section; SPECS frontend row; DemoScript/consultant flow Process → Steps.
- [ ] Archive PB-022 + PB-033; mark spec Implemented.

---

## Execution

Prefer inline sequential tasks (same session). Commit when user asks.
