# Review — pb-083-evidence-slice-3

Design: `.agent-rfc/designs/pb-083-evidence-slice-3.md`
Architecture: `.agent-rfc/designs/pb-083-evidence-architecture.md`

**Files:** `evidence_contract.py`, `evidence_salesforce.py`, `evidence_jira.py`, `evidence_api_extract.py`, `evidence_store.py`, `connector_clients.py`, `connectors_router.py`, `evidence_router.py`, `db_models.py`, `migrations/versions/s130a3b4c5d6_schema_example_value.py`, `tests/test_evidence_salesforce.py`, `tests/test_evidence_jira.py`, `tests/test_connector_write_gate.py`, `tests/test_evidence_store.py`, `apps/web/lib/services/connector-service.ts`, `apps/web/lib/types/index.ts`.

## Pass 1 — findings: 3

- `no-redundant-artifacts` — OK. `SAMPLERS`, `salesforce_fetch_samples`, `jira_fetch_samples` and `_jira_extract` are deleted, not left beside the adapters that replace them; a module introspection confirms `connector_clients` no longer has a `SAMPLERS` attribute. `connector_clients` is now credentials and reachability only, and its docstring says so rather than still describing sampling.
- `validate-on-the-receiving-side` — OK, and this is the deferral PB-084 recorded. The SOQL is built from names `describe` returned, pinned by `test_only_discovered_names_reach_the_query`, which reads the query off the mock transport and asserts it selects exactly the discovered fields. `is_sf_identifier` remains as a second line of defence with its injection cases kept. Jira interpolates nothing: `test_no_mapping_text_reaches_the_query` asserts the JQL is the constant `ORDER BY updated DESC`.
- **PB-084's two accepted costs are now gone, and both are pinned.** `test_apply_calls_no_system` counts extractor calls across a preview and an apply and asserts one, so an import is one live call rather than two. `test_apply_writes_the_extract_it_was_given_not_the_newest` previews, changes the value, previews again, applies the *first* snapshot id, and asserts the first value is written — the "a value that changed since the preview is written as it is now" consequence is closed.
- The PB-084 security property survives the rewrite unchanged: `test_apply_ignores_a_crafted_payload_and_writes_what_the_extract_held` still posts `sourceField: "injected"`, `sourceValue: "pwned"`, `status: "ready"` and still gets `{"Opportunity.StageName": "Closed Won"}` with no `injected` key. `snapshotId` is an identifier, not content: a snapshot from another connector or another engagement is 404 (two tests), and every written value comes from that snapshot's rows.
- P12 checked by serialising a document and searching it: `test_no_credential_reaches_the_document` asserts the Salesforce token and client secret, and the Jira token and email, appear nowhere in the stored evidence.
- Migration `s130a3b4c5d6` ran up, down and up against a scratch database; `alembic heads` reports it as the single head; and `create_all` carries `example_value` so a `create_all` database matches a migrated one.
- **Finding 1 — the adapter tests were reaching the real network.** `_sf_token` built its own `httpx.AsyncClient`, so the transport the test injected never reached the token call: the first run actually hit `acme.my.salesforce.com` and failed with a genuine Salesforce error ("client identifier invalid"). A test that silently makes an outbound call to a third party is a defect in its own right, not just a broken test. `_sf_token` now takes `transport` and the adapter passes it, so the whole extract including the token call runs through one `MockTransport`.
- **Finding 2 — apply had quietly stopped refusing a disconnected connector.** Rewiring apply onto stored evidence dropped the `connected` check PB-084 added. Apply no longer calls the system, so the check is not needed to protect a call — but "disconnect" still means "stop importing from this system", and silently importing after a disconnect would be a surprise. Restored, with a comment saying why it stays, and pinned by `test_apply_refuses_when_the_connector_is_not_connected`.
- **Finding 3 — the Salesforce tests needed a plugin this repo does not use.** They were written with `@pytest.mark.anyio`, which needs an anyio backend fixture and would have meant a new test dependency. The repo already runs async code in tests with plain `asyncio.run` (`test_health`, `test_membership`, `test_ontology_shacl`, `test_step3_data_model`). Rewritten to match, so no dependency is added and the convention stays single.

## Pass 2 — findings: 0

- All three fixes hold. **397 API tests pass**, 41 of them this slice's (11 Salesforce, 14 Jira, 16 write-gate), and 168 web tests pass. `ruff check` is clean across `services/api`, `ruff format --check` clean on every file here, and `eslint` is clean on both web files.
- P15 re-checked on the source side of a preview item, which is where meaning changed. "Field is not in the system's schema" and "Field is in the schema, and this extract carried no value" are separate notes, each pinned by its own test, and `example_value: None` is documented as "none observed", not "the field is empty".
- One writer: `evidence_store.store_document` is the only path that writes a snapshot, and `evidence_router._store` now goes through it, so an API snapshot cannot record its provenance differently from a file one. The audit action distinguishes them (`evidence.extracted` against `evidence.uploaded`) without changing what provenance is required.
- Each adapter owns the mapping convention it already assumed: `Opportunity.StageName` is an object and a field; `Priority.name` is the issue's `priority`, matching how the retired `_jira_extract` read it. No router guesses per connector.
- An unreachable system leaves no snapshot and writes nothing, and apply then refuses with "Run preview first" rather than reaching for the system — one test asserts all three in sequence.
- The web change sends `snapshotId` and nothing else new; `ImportPreviewResult.snapshotId` is optional and nullable, so an older stored preview shape still type-checks.

### Observed, not this slice

- **Neither adapter has ever run against a real Salesforce org or Jira site.** There are no credentials here — PB-001 is operator setup and on the do-not-build list — so what these 25 tests pin is the request this code makes and what it does with a response, not that the vendor answers that way. Field names, `describe` shapes and the `/search/jql` contract are from documentation, not observation. This is the largest open risk in the slice and it cannot be closed without a sandbox org.
- **The evidence store still has no retention or PII policy**, and API extraction now stores observed values from a client's live system in `evidence_schema_fields.example_value`. Values are capped at 500 characters and no snapshot claims redaction, which is honest, but the architecture record assigns a retention and redaction policy to the store and that policy does not exist. Before this is pointed at a real client engagement, that is the gap to close, not the adapters.
- **Objects are a fixed list.** `DEFAULT_OBJECTS` is Opportunity, Account, Order and Case; a mapping against any other object reads as "not in the system's schema" even though the org may have it. Discovering every object is a large read and scoping it was deliberate, but it is a limitation a consultant will meet.
- **Picklist and status values, and status transitions as an event log**, are named in the architecture record and are not here. They are what a conformance matcher for process order needs, which is slice 4's question.
- The step2–step6 tests import the real `main` and so use the dev database and a live Fuseki rather than a per-test database. That is pre-existing and not touched here, but it means the API gate needs both services up: eight of them failed against an empty database and a ninth against a stopped Fuseki until the dev containers were restarted. Worth knowing before reading a red suite as a code failure.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one store writer, one api-extract helper, one mapping resolver per adapter; the sampler deleted rather than duplicated
Group 2 · Quality / safety            [x] checked — query identifiers from discovery, values capped, no credential in a document, tests make no outbound call
Group 3 · Architecture / hygiene      [x] checked — no new package; adapters import no artefact model; migration run up, down and up; create_all parity confirmed
Group 4 · Process                     [x] checked — PB-083/PB-096 stay open with a dated note; PB-084's two deferrals closed and recorded on its archive entry
Group 5 · Intuitive UI                [x] checked — the connectors screen keeps working; the only web change is sending the snapshot id
Group 6 · Signal integrity            [x] checked — "not in the schema" ≠ "no value in this extract"; an API snapshot with no event log still answers "nothing to compare"
Group 7 · Auth & session integrity    [x] checked — PB-084's four consultant gates intact, membership gate unchanged, cross-connector and cross-engagement snapshots 404
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (397 passed), `cd apps/web && npm test` (168 passed), `ruff check services/api/` and `ruff format --check` (clean), `eslint` on the two web files (clean), migration up/down/up against a scratch database, `alembic heads` single.

Not run: Playwright E2E. The connectors screen was **not** clicked — 3001 and 8000 did not answer — and no live Salesforce or Jira was called. GitHub has not run this `main`.
