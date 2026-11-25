---
status: active
scope:
  - apps/web/lib/process/stored-tasks.ts
  - apps/web/lib/process/stored-tasks.test.ts
  - apps/web/lib/connectors/instance-url.ts
  - apps/web/lib/connectors/instance-url.test.ts
  - apps/web/lib/constants/value-streams.ts
  - apps/web/lib/constants/value-streams.test.ts
  - apps/web/lib/types/index.ts
  - apps/web/lib/services/process-service.ts
  - apps/web/lib/services/connector-service.ts
  - apps/web/lib/mock/process-store.ts
  - apps/web/lib/mock/process-store.test.ts
  - apps/web/lib/mock/fixtures/connector-fixtures.ts
  - apps/web/components/connectors/connectors-workspace.tsx
---
# Fabricated counts and demo connector values are not measurements

## Problem

The baseline catalog sets process and class counts from list position (`12 + index * 3`, `28 + index * 5`). The task list, when no process XML is stored, returns the fixture steps (`Task_credit`, `Task_validate`, and the rest). The connector form starts on `https://acme.my.salesforce.com` and `https://acme.atlassian.net`. `connectorService.preview` can still return a client-side "Simulated connector error" without calling the API.

## Approach

- Drop `processCount` and `ontologyClasses` from the baseline catalog. A template names the stream. It does not invent a size.
- Task lists come from the stored BPMN. Empty XML is an empty list. A missing cache entry is an empty list. `listTasks` reads the process API and does not seed the fixture.
- A connector instance URL is the stored URL, or empty. The preview call no longer has a simulate-error branch.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — Tests cover an empty task list, a real XML task, the catalog fields, and an empty instance URL.
- P7 applies — No `any`. The connector workspace stays a client component.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret. The sample hostnames are removed from the form default.
- P13 applies — An empty task list is not filled with fixture steps. A missing URL is not filled with an Acme host.
- P14 n/a — No fixture re-pin. The connector fixture drops the default URL field.
- P15 applies — Empty means nothing stored. It is not a measured catalog size and not a simulated error.
- P16 applies — The form stays editable. Connect still sends the URL the person typed.

## Deviations

none

## Dependencies

none

## Levers

- `failure-is-not-a-result` — A missing process and a missing URL are not fixture content.
- `intuitive-journey` — The connector form does not start on a sample company URL.
