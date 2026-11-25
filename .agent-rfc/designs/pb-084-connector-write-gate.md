---
status: active
scope:
  - services/api/connectors_router.py
  - services/api/connector_clients.py
  - services/api/tests/test_connector_write_gate.py
  - apps/web/lib/services/connector-service.ts
  - apps/web/components/connectors/connectors-workspace.tsx
---
# A connector write is what the server derived, not what the browser posted

## Problem

Three faults, all D-16 in `docs/PRODUCT_BACKLOG.md`.

1. **Apply writes the client's payload.** `ApplyRequest` carries a whole `PreviewResultModel`, and `apply_preview` writes `item.source_value` under `item.source_field` into `element_meta[element]["connectorData"]`. The only server-side check is that a `bpmn_task` target exists in the stored process; `source_field`, `source_value`, `status` and — for any other `target_type` — `target_field` are taken on trust. So a crafted POST can write any value under any key to any real task, and can mark its own items `ready`.
2. **No role gate.** `connect`, `disconnect`, `preview` and `apply_preview` take `ActorDep` and never check the role, although `update_mapping` does (`connectors_router.py:445`) and the UserManual says stakeholders cannot run connectors.
3. **SOQL is built by string formatting.** `salesforce_fetch_samples` splits a mapping's `source_field` on `.` and interpolates both halves into `SELECT {field} FROM {obj} …` (`connector_clients.py:153`). `update_mapping` can PATCH `source_field`, so the query text comes from stored data that a request can change.

## Approach

- **Apply re-derives.** `apply_preview` reads the stored mappings for this engagement, connector and stream, re-samples through `connector_clients.SAMPLERS`, recomputes each item's status with `bpmn_step_status`, and writes only what it derived. The posted preview is not read for values, fields, targets or status. `ApplyRequest.preview` becomes optional and ignored, so an older client still gets a correct answer, and the web stops sending it.
- Apply therefore becomes `async`, like `preview`, and makes its own live call. Two consequences, both accepted here: the system is called twice for one import, and a value that changed since the preview is written as it is now rather than as it was shown. The architecture that fixes both — evidence held server-side and referenced by id — is PB-083, and this slice deliberately does not invent it.
- Apply also refuses when the connection is not connected, as preview already does, and when the sampler raises: nothing is written and the message says no merge was performed. A partial merge is not a success.
- **One gate for the four write paths.** `require_consultant` on `connect`, `disconnect`, `preview` and `apply_preview`, the same call `update_mapping` already makes. The two GETs stay open to any participant: reading which connectors exist is not running one.
- **Identifiers are validated before they reach a query.** `connector_clients` gets one `_is_sf_identifier` check — a leading letter, then letters, digits or underscores, within Salesforce's 80-character limit — applied to both halves of `source_field`. A half that fails is not queried and its sample is `None`, which the preview already renders as "unmapped", matching how an object or field missing from the org behaves today. Allowlisting from real schema discovery, which D-16 asks for, needs discovery that does not exist yet; that stays with PB-083 / PB-095 and is recorded in the review.
- Jira needs no equivalent: its JQL is the constant `ORDER BY updated DESC` and `source_field` only indexes the response, so nothing is interpolated.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. `re` is stdlib.
- P3 gap — PB-103. No new span. The connectors router emits none and this slice does not add the first.
- P4 applies — `test_connector_write_gate.py` covers a stakeholder refused on all four writes, a consultant allowed through the gate, a crafted payload writing nothing, a payload whose items contradict the stored mappings being ignored in favour of them, apply refusing when not connected, apply writing nothing when the sampler raises, and the identifier check against valid names and injection attempts.
- P7 applies — Sync SQLModel sessions and `with get_session()` as the rest of the router; `async def` for the handler that now awaits a sampler, matching `preview`. Full type hints, no new dataclass model, no direct provider SDK call.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route. The semantic matchers that would need `models.yaml` are PB-083.
- P11 applies — The posted preview is untrusted and is no longer read. Mapping strings are untrusted and are validated before they reach SOQL. Sample values from the external system are still written into `connectorData`, which is what import means here; they are stored as data, never executed, and only under a key the server derived from a stored mapping.
- P12 applies — No secret. Credentials stay in the API environment, no token or secret is logged, and the refusal messages carry no credential material.
- P13 applies — No gate or test weakened. This slice adds four role gates and removes a trusted-input path.
- P14 n/a — No fixture re-pin.
- P15 applies — "Not connected", "the system could not be reached", and "nothing was ready" are three different messages, and none of them reports an import that did not happen.
- P16 applies — A sampler failure leaves the process state untouched and says so, so the consultant retries rather than discovering a half-written merge.

## Deviations

none

## Dependencies

none

## Levers

- `validate-on-the-receiving-side` — The server derives every written key and value from its own rows and its own call to the system. The request chooses the engagement, connector and stream, and nothing else.
- `consistent-auth-gates` — All four connector write paths check the same role as the mapping edit, and the documented rule that stakeholders cannot run connectors is now enforced rather than described.
- `failure-mode-visibility` — Not connected, unreachable, and nothing ready are distinguishable, and no case writes a partial merge.
