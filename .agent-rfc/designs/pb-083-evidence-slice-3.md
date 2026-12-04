---
status: active
scope:
  - services/api/evidence_contract.py
  - services/api/evidence_salesforce.py
  - services/api/evidence_jira.py
  - services/api/evidence_api_extract.py
  - services/api/evidence_store.py
  - services/api/connector_clients.py
  - services/api/connectors_router.py
  - services/api/evidence_router.py
  - services/api/db_models.py
  - services/api/migrations/versions/s130a3b4c5d6_schema_example_value.py
  - services/api/tests/test_evidence_salesforce.py
  - services/api/tests/test_evidence_jira.py
  - services/api/tests/test_connector_write_gate.py
  - services/api/tests/test_evidence_store.py
  - services/api/tests/test_evidence_xes.py
  - apps/web/lib/services/connector-service.ts
  - apps/web/lib/types/index.ts
  - apps/web/components/connectors/connectors-workspace.tsx
---
# Salesforce and Jira become adapters, and the sampler retires

Slice 3 of `.agent-rfc/designs/pb-083-evidence-architecture.md`. Slices 1 and 2
built the contract, the store and four file adapters. This one puts the two
system connectors behind the same seam and deletes the path that went round it.

## Problem

`connector_clients.SAMPLERS` is the last code that reads a client system
without producing evidence. Three consequences, all recorded earlier:

- **Nothing is stored, so every request re-reads the system.** PB-084 had to
  make apply re-derive from a fresh sample, and accepted that one import is
  two live calls and that "a value that changed since the preview is written
  as it is now, not as it was shown". That is the accepted cost this slice was
  always meant to remove.
- **There is no schema discovery, so SOQL identifiers cannot be allowlisted.**
  PB-084 could only check that a mapping's two halves look like identifiers
  (`_is_sf_identifier`) and recorded the real fix — allowlisting from
  discovery, which D-16 asks for — as waiting on this slice.
- **Evidence is one value per mapped field**, with no provenance, so no
  finding can cite where it came from and re-running a match means calling
  the system again.

## Approach

**Contract 1.2 — `example_value` on a schema field.** Discovery says a field
exists; an example value is an observation about that field, so it belongs on
the field rather than in `samples`. `samples` keeps meaning a record, which is
what a file upload provides. One additive field, no section added, and a
stored `1.0` or `1.1` document still means what it meant.

**Two API adapters — `evidence_salesforce.py`, `evidence_jira.py`.** Each
knows one system and emits an `EvidenceDocument` with `source_kind: "api"`:

- Salesforce: `GET /sobjects` then `describe` per object of interest gives
  objects, fields and types. **The query is then built only from names
  discovery returned**, so a mapping string never reaches SOQL — that is the
  allowlist D-16 asked for, and `_is_sf_identifier` becomes a second line of
  defence rather than the only one.
- Jira: `GET /rest/api/3/field` gives the field catalogue; the latest issues
  give example values, resolved as `_jira_extract` resolved them. Jira's
  object is `issue`, which is the shape its mapping strings already assume.
- Both take an optional `httpx` transport so the tests drive them through
  `httpx.MockTransport` instead of monkeypatching a module global. There are
  no credentials for a live system here (PB-001 is operator setup and on the
  do-not-build list), so **these adapters are tested against mocked HTTP and
  have not been run against a real org or site.** That is stated in the
  review, not implied away.

**One persistence path — `evidence_store.py`.** Writing a snapshot, finding
the latest one for a connector, and indexing a snapshot's schema move out of
`evidence_router` so the connectors router can use them without importing a
router. Both routers then write a snapshot the same way, which is what stops
an API snapshot from recording its provenance differently from a file one.
Each adapter also owns the mapping convention it already assumes:
`Opportunity.StageName` is an object and a field for Salesforce, while
`Priority.name` is the issue's `priority` for Jira, so that resolution sits in
the adapter rather than in a router guessing per connector.

**`connector_clients` becomes the credentials module.** It keeps `configured`,
`missing_credentials_hint`, `VALIDATORS`, `_sf_token` and `_jira_auth`, which
the adapters use. `SAMPLERS`, `salesforce_fetch_samples`, `jira_fetch_samples`
and `_jira_extract` are deleted: nothing may read a system without producing
evidence.

**Preview extracts and stores; apply reads what was stored.**
`POST /connectors/{id}/{type}/preview` makes one live call, stores an API
snapshot through the same `_store` path the file uploads use, matches the
engagement's mappings against that snapshot and the stored process, and
returns the preview with the new `snapshotId`.
`POST /connectors/{id}/{type}/apply` takes that `snapshotId` and writes from
that snapshot. **No live call at all**, so one import is one call, and the
consultant's accept writes the evidence they actually looked at. This is
D-16's "triage decisions reference server-held findings by id, never a
client-posted payload" — the id names server-held evidence, and the values
still come from the server's own row, never from the request.

`snapshotId` is optional: an older client that omits it gets the latest
snapshot for that engagement, connector and stream, and apply with no
snapshot at all refuses with "run preview first" rather than calling the
system. The web sends it, which also adds it to `ImportPreviewResult` in
`apps/web/lib/types/index.ts` as an optional, nullable field, so a preview
stored in the older shape still type-checks.

Two version pins move with the contract: `test_evidence_xes.py` and
`test_evidence_store.py` assert the version a *newly written* document
carries, which becomes `1.2`. The test that a stored `1.0` document still
reads back as `1.0` is untouched, which is the assertion that actually
guards the compatibility window.

**The source side of a preview item changes meaning, honestly.** It was "a
live query returned a value". It becomes two distinguishable facts: the field
is not in the system's schema, or it is in the schema and this extract carried
no example value for it. Both are `unmapped` as before, with different notes,
so the screen keeps working and says something truer.

**Not in this slice:** picklist and status values, and status transitions as
an event log — the record names them, but they are what a conformance matcher
for process order needs, and that is slice 4's question, not an adapter's. No
triage actions, no UI beyond passing the snapshot id, no retention policy.

## Pillars

- P1 applies — This design before the edits, under the architecture record it implements.
- P2 applies — No new package. `httpx` is already a dependency and `MockTransport` ships with it.
- P3 gap — PB-103. Extraction is exactly where the record wants a span and still has none; this slice does not add the first.
- P4 applies — Each adapter is tested through `httpx.MockTransport`: discovery, example values, an unreachable system, a non-200, and for Salesforce that only discovered names are queried. The router tests cover preview storing a snapshot, apply writing from it with no live call, apply refusing with no snapshot, a snapshot from another connector or engagement being refused, and PB-084's crafted-payload test passing unchanged.
- P7 applies — Async where a system is awaited, sync sessions elsewhere, full type hints, no new dataclass model, no provider SDK.
- P8 applies — An API snapshot carries the same provenance as a file one: system, instance, extract id, `extracted_at`, `extracted_by`.
- P9 n/a — No worker. Extraction stays in the request; moving it to one is a later decision.
- P10 n/a — No LLM route.
- P11 applies — The system's response is untrusted: only names discovery returned are interpolated into SOQL, values are stored as data and only ever written into `connectorData` under a key the server derived from a stored mapping, and a value's length is capped. The apply payload is still not read for values.
- P12 applies — Credentials stay in the API environment and in `connector_clients`; no token or secret reaches a snapshot, an error message or an audit detail. The instance URL already stored on the connection is the only location recorded.
- P13 applies — No gate or test weakened. PB-084's consultant gates and its crafted-payload test stay; the identifier check stays as defence in depth behind the allowlist.
- P14 applies — The mocked describe and issue payloads are the fixtures these adapters are measured against and live in the test files.
- P15 applies — "Not in the schema" and "no example value in this extract" are different notes. An API snapshot with no event log still answers "nothing to compare" for conformance, as slice 2 established.
- P16 applies — A system that cannot be reached leaves no snapshot and no write, and says so. Apply with no snapshot refuses instead of silently calling the system.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — One stored snapshot answers preview, apply and any later match, instead of each request re-reading the system.
- `validate-on-the-receiving-side` — Query identifiers come from discovery, not from stored mapping text; the apply body still supplies nothing but ids.
- `no-redundant-artifacts` — `SAMPLERS` and its two functions are deleted rather than left beside the adapters that replace them.
- `failure-mode-visibility` — An unreachable system, a field absent from the schema, and a field with no example value are three different answers.
