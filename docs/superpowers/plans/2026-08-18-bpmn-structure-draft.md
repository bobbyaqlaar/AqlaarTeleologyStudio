# BPMN Structure Draft Agent (PB-021) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Consultant agent drafts BPMN structure diffs (add/remove/rename/reorder); Accept applies one op to stored `bpmn_xml` + meta; BPMN tab UI for draft/accept/dismiss.

**Architecture:** Stateless `draft-bpmn-edits` LLM endpoint (like ontology-links). `apply-bpmn-edit` mutates task list then rebuilds XML via `linear_bpmn` when diagram is linear; else best-effort or 422. Web panel on Process BPMN tab.

**Tech Stack:** FastAPI, `llm.py`, ElementTree / `linear_bpmn`, Next.js process workspace.

**Spec:** `docs/superpowers/specs/2026-08-18-bpmn-structure-draft-design.md`

## Global Constraints

- Diff proposals only — no full XML replace.
- Ops: `add` | `remove` | `rename` | `reorder` only.
- Draft endpoint writes **nothing** to DB (except audit).
- Apply one proposal at a time; consultant only.
- `remove` clears `element_meta[taskId]`.
- Prefer `render_linear_bpmn` when map is linear; non-linear unsafe → 422.
- Cap proposals (e.g. ≤10) in prompt/schema.
- Do not invent gateways/subprocesses.

---

## File map

| File | Role |
|------|------|
| `services/api/bpmn_edit.py` | Detect linear; apply ops to task list; rebuild XML |
| `services/api/agents_router.py` | `draft-bpmn-edits`, `apply-bpmn-edit` |
| `services/api/tests/test_bpmn_edit.py` | Unit tests for apply helpers |
| `apps/web/lib/api/agent-service.ts` | Client methods |
| `apps/web/components/process/bpmn-edit-proposals-panel.tsx` | Proposal UI |
| `apps/web/components/process/process-workspace.tsx` | Wire button + panel |
| Docs + archive | SPECS, UserManual, PB-021 |

---

### Task 1: `bpmn_edit` helpers + unit tests

**Files:** Create `services/api/bpmn_edit.py`, `services/api/tests/test_bpmn_edit.py`

**Interfaces:**
- `is_linear_process(xml: str) -> bool` — true if single process, tasks + sequenceFlow only (no gateway/subprocess), one happy path
- `tasks_ordered(xml: str) -> list[dict]` — id, name (+ optional unit from lanes/meta)
- `apply_op_to_tasks(tasks, op) -> list[dict]` — pure list transform; raises `ValueError` on bad ids
- `rebuild_bpmn(stream_type, tasks, meta) -> str` — uses `render_linear_bpmn` with units from meta/`operations` fallback
- `apply_bpmn_op(xml, meta, proposal) -> tuple[str, dict]` — high-level: if not linear and op needs structure change beyond rename → raise; rename may patch name attr in place even if non-linear

- [ ] **Step 1: Failing tests** with sample linear XML fixture (Start→T1→T2→End)

```python
def test_rename_updates_name():
def test_remove_drops_task_and_meta():
def test_add_after_inserts():
def test_reorder_moves():
def test_bad_task_id_raises():
def test_non_linear_structure_op_rejected():  # optional minimal gateway fixture
```

- [ ] **Step 2: Implement helpers → tests PASS**

- [ ] **Step 3: Commit**

```bash
git commit -m "feat(api): BPMN edit helpers for structure proposals"
```

---

### Task 2: Agent endpoints draft + apply

**Files:** `agents_router.py`, extend tests

**Endpoints:**
- `POST /{eng}/{stream}/draft-bpmn-edits` → `{ proposals, source }`
- `POST /{eng}/{stream}/apply-bpmn-edit` body = one proposal → process state (reuse process response model or slim `{ bpmnXml, elementMeta }`)

**Draft:**
- Build user prompt from tasks, tags, comments (trim), gaps if cheap
- JSON schema for proposals array
- Filter hallucinated task ids; clamp length ≤10
- Audit `agent.bpmn_edits_drafted`

**Apply:**
- Load state; call `apply_bpmn_op`; save; audit `agent.bpmn_edit_applied`
- 422 on ValueError / non-linear

- [ ] **Step 1: Implement + test apply via helper (HTTP optional if TestClient heavy)**

- [ ] **Step 2: Commit**

```bash
git commit -m "feat(api): draft-bpmn-edits and apply-bpmn-edit agents"
```

---

### Task 3: Web — proposals panel on BPMN tab

**Files:**
- `agent-service.ts` — `draftBpmnEdits`, `applyBpmnEdit`
- `bpmn-edit-proposals-panel.tsx`
- `process-workspace.tsx` — button + panel state; reload process after accept

**UI:**
- **Draft structure with AI** next to Draft tags (consultant)
- List proposals: op badge, name/task, rationale, Accept / Dismiss
- Accept → apply → refresh BPMN editor XML from process service
- Dismiss → remove from local list
- Empty/error toasts

- [ ] **Step 1: Implement + tsc filter**

- [ ] **Step 2: Commit**

```bash
git commit -m "feat(web): BPMN structure draft proposals panel"
```

---

### Task 4: Docs + archive PB-021

- SPECS agents table row; UserManual Process §; PRODUCT_BACKLOG remove; PRODUCT_ARCHIVE add; spec Status Implemented + Done when

- [ ] **Step 1: Docs + commit**

```bash
git commit -m "docs: archive PB-021 BPMN structure drafting agent"
```

---

## Spec coverage

| Spec | Task |
|------|------|
| Helpers linear apply | 1 |
| draft + apply APIs | 2 |
| BPMN tab UI | 3 |
| Docs archive | 4 |
| Full XML / cron / gateways | Out |

## Placeholder scan

No TBD; proposal field names match spec.

---

## Execution

Prefer sequential tasks. Commit per execution mode.
