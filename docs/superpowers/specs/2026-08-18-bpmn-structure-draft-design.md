# BPMN Structure Drafting Agent (Diff Proposals) — Design Spec

**Date:** 2026-08-18  
**Status:** Implemented  
**Completed:** 2026-08-18  
**Backlog:** PB-021 — archived 2026-08-18  
**Builds on:** Spec §16 drafting agents; `draft-process-tags` / `draft-ontology-links` draft-then-verify pattern; `process_states.bpmn_xml` + `element_meta`; `linear_bpmn.render_linear_bpmn`  
**Out of scope:** Whole-XML replace; auto-apply; inventing complex gateways/lanes; unsupervised apply

---

## Goal

After workshops, consultants can ask an optional agent to propose **structural BPMN edits** (add / remove / rename / reorder tasks). Proposals are **draft-then-verify**: nothing writes `bpmn_xml` until Accept.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Proposal style | **Diff ops**, not full alternate XML |
| Ops | `add`, `remove`, `rename`, `reorder` |
| Persist until accept | **No** — stateless agent response; client holds list (same as ontology-links) |
| Apply | Per-proposal Accept → mutate stored BPMN + meta |
| Auth | Consultant only |
| Auto-apply / schedule | Out of this slice (may add `job_type` later) |
| Complex BPMN | Best-effort on free-form diagrams; prefer linear sequence rewrite when map is linear |

---

## Proposal model

```json
{
  "proposals": [
    {
      "id": "prop-…",
      "op": "add",
      "name": "Validate credit hold",
      "afterTaskId": "Task_12",
      "rationale": "Gap notes credit checks after order entry"
    },
    {
      "id": "prop-…",
      "op": "remove",
      "taskId": "Task_3",
      "rationale": "Step unused in client reality"
    },
    {
      "id": "prop-…",
      "op": "rename",
      "taskId": "Task_5",
      "name": "Confirm shipment with 3PL",
      "rationale": "Workshop language"
    },
    {
      "id": "prop-…",
      "op": "reorder",
      "taskId": "Task_8",
      "afterTaskId": "Task_2",
      "rationale": "Handoff should follow capture"
    }
  ],
  "source": "openrouter|…"
}
```

**Field rules:**

| `op` | Required | Notes |
|------|----------|-------|
| `add` | `name`, `afterTaskId` (or null = start) | New task id generated on apply |
| `remove` | `taskId` | Clears `element_meta[taskId]` on apply |
| `rename` | `taskId`, `name` | Updates BPMN name/label only |
| `reorder` | `taskId`, `afterTaskId` | Places task after target (null = first) |

Every proposal has `id`, `op`, `rationale`.

---

## API

### `POST /api/v1/agents/{engagement_id}/{stream_type}/draft-bpmn-edits`

- Consultant.  
- Load process BPMN + element meta + open comments + optional teleology/alignment gaps for stream.  
- LLM via shared `llm.py` + JSON schema for proposals.  
- Return `{ proposals, source }` — **no DB write**.  
- Audit: `agent.bpmn_edits_drafted` with counts.

### `POST /api/v1/agents/{engagement_id}/{stream_type}/apply-bpmn-edit`

- Consultant.  
- Body: one proposal object (same shape).  
- Validate task ids exist (for remove/rename/reorder); apply mutation; save `process_states`.  
- Response: updated process state summary (or full process GET shape).  
- Audit: `agent.bpmn_edit_applied` with `op` + task ids.

**Dismiss:** client-only (drop from list); no API required.

---

## Apply semantics

1. Parse current `bpmn_xml`; extract ordered task list (reuse `extract_tasks` / ElementTree).  
2. Apply op to task list (and names).  
3. Prefer rebuild via `render_linear_bpmn` when current diagram is linear (single sequence, no gateways) — preserves lanes by function unit when known from meta.  
4. If non-linear: best-effort mutate task name / insert task on sequence / remove task + reconnect flows; if unsafe, return **422** with message to simplify map or apply manually.  
5. On `remove`: delete `element_meta` key for that task id.  
6. On `add`: new id; empty meta until tags drafted.  
7. Persist XML + meta; bump timestamps.

**Safety:** Never auto-run apply for all proposals in one shot in v1 (Accept one at a time). Optional “Accept all” later.

---

## UI

Process workspace **BPMN diagram** tab:

- Button **Draft structure with AI** (consultant).  
- Panel: proposal cards with op badge, rationale, **Accept** / **Dismiss**.  
- After Accept: refresh editor from process load; toast success.  
- Copy: “Proposals do not change the diagram until you Accept.”

Steps tab: out of scope for this button (optional later: mirror list).

---

## Grounding (LLM context)

Include at minimum:

- Ordered task names + ids  
- Function unit / systems tags when present  
- Open process comments (trimmed)  
- Teleology gaps / ambitions for stream if cheap to load  

Instruct model: only propose ops on real task ids; prefer small set (e.g. ≤10); no gateway invention.

---

## Out of scope

- Full XML side-by-side replace  
- Auto-apply or cron schedule for this agent  
- Gateway / message-flow / subprocess drafting  
- Actor–Method step library generation (separate path)  
- Hard-delete engagement data beyond task meta clear on remove

---

## Done when

- [x] `draft-bpmn-edits` returns grounded proposals (no write)  
- [x] `apply-bpmn-edit` applies add/remove/rename/reorder and persists BPMN  
- [x] Remove clears element meta for that id  
- [x] BPMN tab UI: draft + accept/dismiss  
- [x] Audit events; SPECS + UserManual; PB-021 archived  
- [x] Tests: apply rename/remove on sample linear XML; reject bad taskId

---

## Spec self-review

- Diff vs full-XML locked.  
- Stateless proposals locked.  
- Full four ops locked; complex diagram failure mode = 422.  
- Draft-then-verify preserved.
