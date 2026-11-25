# Review — pb-084-connector-write-gate

Design: `.agent-rfc/designs/pb-084-connector-write-gate.md`

**Files:** `services/api/connectors_router.py`, `services/api/connector_clients.py`, `services/api/tests/test_connector_write_gate.py`, `apps/web/lib/services/connector-service.ts`, `apps/web/components/connectors/connectors-workspace.tsx`.

## Pass 1 — findings: 2

- `validate-on-the-receiving-side` — OK. `_derive_preview` is the only source of what apply writes: stored mappings for this engagement, connector and stream, a live sample, and `bpmn_step_status` against the stored process. The request supplies the stream and nothing else.
- **The vulnerability was reproduced before it was fixed.** Against `f31e451`, `test_apply_ignores_a_crafted_payload_and_writes_what_it_derived` failed with `assert {'injected': 'pwned'} == {'Opportunity.StageName': 'Closed Won'}` — a posted item with a `source_field` and `source_value` no mapping backs, marked `ready` by the client, written into `element_meta["Task_1"]["connectorData"]`. After the change the same request writes `{'Opportunity.StageName': 'Closed Won'}` and the crafted key is absent.
- `consistent-auth-gates` — OK on the API: `connect`, `disconnect`, `preview` and `apply_preview` call `require_consultant`, the same call `update_mapping` already made. A stakeholder gets 403 on all four and the process state stays empty. The two GETs stay open to any participant, which is deliberate: reading which connectors exist is not running one.
- **Finding 1 — the UI offered an action the server now refuses.** `ConnectorCard`, `FieldMapTable` and `ImportPreviewPanel` all take `canEdit`, so connect, disconnect, mapping edits and apply were already hidden from a stakeholder — but the "Run preview" button's `disabled` was only `!connected || !supportedStreams.length || previewLoading`. Adding the server gate without this would have given a stakeholder a live button that returns a raw 403. Verified by reading the component, then fixed: `!canEdit` is now first in that condition.
- **Finding 2 — `ApplyRequest.preview` was dead weight that could still reject a request.** I first kept the field as `PreviewResultModel | None` for wire compatibility. Since it is never read, a typed field only adds a way to fail: an older or malformed client payload would 422 on a value the server ignores. `ConfigDict(populate_by_name=True)` does not forbid extra keys, so dropping the field accepts the old request and ignores the payload. Removed; `ApplyRequest` is now `stream_type` alone, and the docstring says why.
- `failure-mode-visibility` — OK. Not connected ("Connect to the system before importing."), unreachable ("Connector error — no merge performed. …") and nothing ready (`applied: 0`) are three distinguishable answers, each with the process state untouched. Apply now also refuses when the connection is not connected, which it did not check before.
- P12 re-checked in the diff: no credential or token in any new message. `_is_sf_identifier` rejects rather than quotes, so no attempt is made to make arbitrary text query-safe.
- Jira needs no identifier guard: its JQL is the constant `ORDER BY updated DESC` and `source_field` only indexes the parsed response (`_jira_extract`). Checked, not assumed.
- Rollback safety from PB-076 still holds: `_ensure_state` is the first statement inside `_derive_preview`'s session, and apply's own session block no longer calls it, so no caller has a pending write when a seed race rolls back.

## Pass 2 — findings: 0

- Both fixes hold. 255 API tests pass (9 in this file), 168 web tests pass, `ruff check` and `ruff format --check` clean on all three Python files at the pinned 0.15.20.
- `preview` and `apply` now share one derivation, so a write cannot be wider than a preview of the same engagement — the two cannot drift apart.
- The four `require_consultant` calls sit before any side effect. In `connect` the gate precedes the `configured` check, so a stakeholder gets 403 rather than a 503 that would tell them whether credentials are set.

### Accepted consequences, recorded

- **Apply calls the external system a second time.** One import is now two live calls, and a value that changed since the preview is written as it is now, not as it was shown. That is the price of not trusting the payload without a server-held preview. The architecture that removes it — evidence stored with provenance and referenced by id — is PB-083, which this slice deliberately did not invent.
- **Identifier validation is not schema-discovery allowlisting.** D-16 asks for object and field names allowlisted from discovery; there is no schema discovery in the tree. `_is_sf_identifier` is the narrower guarantee: nothing but a bare identifier reaches SOQL. The stronger check stays with PB-083 / PB-095.
- **The two web changes are not covered by `npm test`**, which runs `lib/**` only, so the `canEdit` condition and the dropped request body are verified by reading, not by a test. The connectors page was **not** clicked: 3001 and 8000 did not answer.
- PB-083 and PB-096 remain Open. This slice closes PB-084 alone; the PB-083 architecture record is written separately and unlocks no code.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one derivation shared by preview and apply; one identifier check for both SOQL halves
Group 2 · Quality / safety            [x] checked — no client value reaches a write; identifiers rejected, not escaped
Group 3 · Architecture / hygiene      [x] checked — no new package; no new dataclass model; apply is async like preview
Group 4 · Process                     [x] checked — PB-084 archived, D-16 closed with a dated sentence; PB-083/096 left open
Group 5 · Intuitive UI                [x] checked — no button offers an action the API refuses
Group 6 · Signal integrity            [x] checked — not connected, unreachable and nothing ready are distinct; none reports an import that did not happen
Group 7 · Auth & session integrity    [x] checked — four write paths gated on consultant; reads unchanged; membership gate and engagement 404 untouched
```

Gates run: `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (255 passed), `cd apps/web && npm test` (168 passed), `ruff check` / `ruff format --check` (clean). `npx eslint` on the two web files reports three `react-hooks/set-state-in-effect` errors at `connectors-workspace.tsx:103`, `:108` and `:113`, all pre-existing and outside this diff, whose only hunk in that file is at line 345.

Not run: Playwright E2E. GitHub has not run this `main`.
