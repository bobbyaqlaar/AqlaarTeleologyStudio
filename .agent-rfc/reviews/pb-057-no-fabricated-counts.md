# Review — pb-057-no-fabricated-counts

Design: `.agent-rfc/designs/pb-057-no-fabricated-counts.md`

**Files:** `apps/web/lib/process/stored-tasks.ts`, `apps/web/lib/process/stored-tasks.test.ts`, `apps/web/lib/connectors/instance-url.ts`, `apps/web/lib/connectors/instance-url.test.ts`, `apps/web/lib/constants/value-streams.ts`, `apps/web/lib/constants/value-streams.test.ts`, `apps/web/lib/types/index.ts`, `apps/web/lib/services/process-service.ts`, `apps/web/lib/services/connector-service.ts`, `apps/web/lib/mock/process-store.ts`, `apps/web/lib/mock/process-store.test.ts`, `apps/web/lib/mock/fixtures/connector-fixtures.ts`, `apps/web/components/connectors/connectors-workspace.tsx`

## Pass 1 — findings: 0

- `failure-is-not-a-result` — OK. Empty BPMN parses to no tasks. `getTaskSummaries` for an id that was never stored returns `[]`, not `Task_credit`. `listTasks` uses that parser on the process API body. A blank connector URL stays `""`.
- `intuitive-journey` — OK. The connector form initial state is empty for both systems, and a loaded connection uses `connectorInstanceUrl`. The catalog templates have no `processCount` or `ontologyClasses`.
- Preview no longer has a `simulateError` argument or a client-side simulated payload. A 5xx preview still returns the server message.
- `ensureProcessState` can still seed fixture BPMN for local mutators that the screens do not call. The task list on the process and ontology pages does not use that path.

The screens were not clicked. Port 3001 was not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one task parser, one URL function
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-057 archived
Group 5 · Intuitive UI                [x] checked — empty connector URL, no invented catalog size
Group 6 · Signal integrity            [x] checked — empty is empty, not a fixture
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `cd apps/web && npm test` (131 passed). No API files changed. GitHub has not run this main.
