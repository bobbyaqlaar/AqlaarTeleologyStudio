---
status: active
scope:
  - apps/web/lib/primary-before-draft.ts
  - apps/web/lib/primary-before-draft.test.ts
  - apps/web/lib/draft-stamp.ts
  - apps/web/lib/draft-stamp.test.ts
  - apps/web/lib/api/agent-trigger-service.ts
  - apps/web/components/ontology/ontology-workspace.tsx
  - apps/web/components/process/process-workspace.tsx
---
# Show the process and the ontology before the AI draft

## Problem

Opening ontology waits on the link draft before it leaves "Loading data model…". Opening the process map waits on gap analysis, and a failed analysis fails the whole load, so the map never appears. A draft failure on ontology is swallowed and looks the same as "nothing to propose". The 60 second draft gap lives in module memory, so a reload starts another call.

## Approach

- `primaryBeforeDraft` returns the loaded artefact once the primary read finishes, and starts the draft without awaiting it. The draft promise resolves to null when the draft finishes, or to a message when it throws. That message is not a skipped check.
- Process load stores the process state and the task list, then starts gap analysis. Ontology load stores the graph, then starts the link draft for a consultant. Either failure sets a warning on the page that is already showing.
- A draft slot is claimed in a store the caller supplies. The trigger service uses memory plus `localStorage` when the browser has it, so a reload inside 60 seconds does not start a second ontology draft. A full store does not hide the page.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — The helper test shows the primary result while the draft is still running, and a thrown draft becomes a message. The stamp test shows a second claim inside the window does not run.
- P7 applies — No `any`. The two workspaces stay client components.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — The draft still uses the existing agent call. No new model route.
- P11 n/a — No retrieved document.
- P12 applies — No secret is written into the draft stamp.
- P13 applies — A draft failure is a message. It does not clear the loaded artefact or set the workspace load to error.
- P14 n/a — No fixture re-pin.
- P15 applies — A finished draft is null. A failed draft is a message. A claim that does not run is a false return, not a successful draft.
- P16 applies — The draft failure is shown on the page that already has the artefact. The next step is the existing manual draft button.

## Deviations

none

## Dependencies

none

## Levers

- `failure-mode-visibility` — A failed gap analysis or link draft leaves a warning. The map or the graph stays.
- `when-the-fallback-fails` — The draft is not the load. Its failure does not replace the artefact with the workspace error screen.
- `ambiguous-signals` — Null is a finished draft. A message is a failure. A refused claim is a draft that did not start.
