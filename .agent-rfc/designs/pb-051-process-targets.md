---
status: active
scope:
  - services/api/process_targets.py
  - services/api/tests/test_process_targets.py
  - services/api/connectors_router.py
  - services/api/ontology_router.py
  - services/api/db.py
  - apps/web/lib/mock/fixtures/connector-fixtures.ts
  - apps/web/lib/mock/process-store.ts
  - apps/web/lib/process/process-targets.ts
  - apps/web/lib/process/process-targets.test.ts
  - apps/web/components/ontology/bpmn-link-panel.tsx
  - apps/web/components/ontology/ontology-workspace.tsx
  - apps/web/components/connectors/field-map-table.tsx
---
# A link or a mapping names a step in this process

## Problem

Connector defaults target `Task_validate`, `Task_credit`, and the other fixture steps. Those ids are not in the stored baseline. Preview can still call that ready when the process has no tasks, and Apply can match a label instead of the id, then report a completed import. A BPMN link can be stored for an id that is not in the process. The local process seed still builds the fixture catalog.

## Approach

- A `bpmn_task` target is unmapped when blank, a conflict when the id is not in the process task ids, and ready only when the id is in that set. An empty task set does not make a fixture id ready. Apply writes only that id. It does not match the label. Nothing written does not update the last-applied time and does not say the import was applied.
- New default mappings keep the source field and leave the process step blank.
- Creating a BPMN link returns 422 when the id is not in the stored process, or in the baseline file when no process is stored. Unlink of a bad id stays allowed. The link panel names stored links that are not in the process.
- The local process seed is an empty process. A fresh demo comment anchors to `Task_9_2_1_3`, which is in the generic Order to Cash baseline. Existing databases are not rewritten.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — The status tests cover a blank target, a fixture id against an empty set, a fixture id against a real step, and a real id. The web test covers the same split and the empty local seed.
- P7 applies — No `any`. The panels stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route. Drafted links were already dropped when the task id was not in the process.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The check is the id set. A matching label does not satisfy it.
- P14 n/a — No fixture re-pin. The fresh-database comment id changes. Existing rows stay.
- P15 applies — Blank, not in the process, and in the process are three statuses. Applied zero is not a completed import.
- P16 applies — A refused link does not write. Apply of a miss leaves the process meta as it was.

## Deviations

none

## Dependencies

none

## Levers

- `failure-is-not-a-result` — A fixture id is a conflict, and an import that wrote nothing says so.
- `no-fake-offline-fallback` — The local process seed is empty, not the fixture catalog.
