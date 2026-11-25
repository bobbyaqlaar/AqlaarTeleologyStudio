# Review — pb-051-process-targets

Design: `.agent-rfc/designs/pb-051-process-targets.md`

**Files:** `services/api/process_targets.py`, `services/api/tests/test_process_targets.py`, `services/api/connectors_router.py`, `services/api/ontology_router.py`, `services/api/db.py`, `apps/web/lib/mock/fixtures/connector-fixtures.ts`, `apps/web/lib/mock/process-store.ts`, `apps/web/lib/process/process-targets.ts`, `apps/web/lib/process/process-targets.test.ts`, `apps/web/components/ontology/bpmn-link-panel.tsx`, `apps/web/components/ontology/ontology-workspace.tsx`, `apps/web/components/connectors/field-map-table.tsx`

## Pass 1 — findings: 0

- `failure-is-not-a-result` — OK. `bpmn_step_status("Task_validate", set())` is `conflict`. A blank target is `unmapped`. `Task_9_2_1_3` against that same id is `ready`. `apply_message(0, "o2c")` starts with "Nothing applied." Apply does not set `last_applied_at` when nothing was written, and it does not match a label.
- `no-fake-offline-fallback` — OK. `ensureProcessState` stores empty XML and empty element meta. It does not contain `Task_requisition` or "Create requisition".
- New `bpmn_task` defaults have an empty `targetField`. The link panel names a stored id that is not in the task list, and an empty task list says there are no steps.
- Creating a link checks the stored process, then the baseline file. Unlink is not refused. Existing connector rows are not rewritten. The owl-class default `ots:ProductConcept` is not a process step and was not this row. PB-076 stays open.
- The ontology page and the connectors page were not clicked.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one status function for preview, apply, and the link write
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-051 archived
Group 5 · Intuitive UI                [x] checked — a missing step is named; an empty map says Not mapped
Group 6 · Signal integrity            [x] checked — blank, missing, and present stay distinct; nothing applied is not a completed import
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `pytest services/api/tests/test_process_targets.py` (5 passed). `cd apps/web && npm test` (148 passed). `ruff check` on the API files passed. The screens were not clicked. GitHub has not run this main.
