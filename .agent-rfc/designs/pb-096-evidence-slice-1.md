---
status: active
scope:
  - services/api/evidence_contract.py
  - services/api/evidence_event_log.py
  - services/api/evidence_conformance.py
  - services/api/evidence_router.py
  - services/api/db_models.py
  - services/api/main.py
  - services/api/migrations/versions/q110e1d2c3b4_evidence_store.py
  - services/api/tests/test_evidence_event_log.py
  - services/api/tests/test_evidence_conformance.py
  - services/api/tests/test_evidence_store.py
---
# Evidence v1, a store, and one file adapter

Slice 1 of the order in `.agent-rfc/designs/pb-083-evidence-architecture.md`:
the contract, the store, one event-log CSV adapter, and deterministic
conformance findings, read-only. It is the first build against PB-096 — file
evidence for an engagement with no system API — and it lands without PB-056,
PB-061 and PB-081, which the triage ground needs.

## Problem

There is no evidence layer. `connectors_router` is the whole of it, and what it
has is one sample value per mapped field, fetched live on every preview and
again on every apply (PB-084), matched by exact id against BPMN task ids, with
nothing stored. An engagement with no system API has no way to bring its own
process data in at all, which is the case the PO called the common one.

Nothing downstream can be built on that: a matcher cannot re-run without
re-calling the system, and there is no record of where a claim came from.

## Approach

Four pieces, in the order evidence moves.

**1 · The contract — `evidence_contract.py`.** `EvidenceDocument` carries
provenance and one section. Provenance is part of the document, not metadata
bolted on: `source_kind`, `source_system`, `source_name`, `extract_id`,
`extracted_at`, `extracted_by`, `contract_version`. The section in v1.0 is
`events`: `EvidenceEvent(case_key, activity, occurred_at, ordinal)`.

`EVIDENCE_CONTRACT_VERSION = "1.0"` and the document declares the version it
was written under. Schema, status values, metrics and redacted samples are
additive sections in later slices with a version bump; v1.0 does not declare
fields nothing fills, because a contract whose sections are always empty tells
a reader nothing.

**2 · The adapter — `evidence_event_log.py`.** CSV text to an
`EvidenceDocument`, and nothing else: it knows no table and no artefact.
Deliberately strict, because the input is untrusted and a silent repair is
worse than a refusal:

- Required headers `case`, `activity`, `timestamp`, matched case-insensitively
  after trimming. A missing one is a 422 naming what was missing and what was
  found. No alias guessing.
- Caps on bytes and rows; over either is a refusal that says which cap and what
  the limit is.
- A blank activity, a blank case or an unparseable timestamp refuses the upload
  and names the row number. No row is dropped and no value is invented.
- Rows are ordered by `(case, timestamp, position in file)`, so `ordinal` is
  deterministic for equal timestamps.

**Real case identifiers are not stored.** A case id in a client's event log is
usually an order, ticket or customer number. Conformance needs only the
grouping and the order within a case, not the identity, so the adapter projects
each distinct case to an opaque `case-N` in first-seen order. That is the
redaction the PO's answer asks the store to have, applied at the adapter where
the architecture record puts it. Tracing a finding back to a named case would
be a later, deliberate decision, not a side effect of this slice.

**3 · The store — two tables and a migration.** `evidence_snapshots` holds
provenance plus a `summary` of counts; `evidence_events` holds the rows, with
`ON DELETE CASCADE` to its snapshot, and the snapshot cascading from the
engagement. Both declare their cascade in the model and in the migration
(`q110e1d2c3b4`, on `p100a1b2c3d4`), so `create_all` and a migrated database
agree — the parity PB-064 had to fix after the fact. A snapshot is immutable:
there is no update endpoint, and a re-upload is a new snapshot, so provenance
cannot be rewritten.

**4 · Conformance — `evidence_conformance.py`.** A pure function over the
snapshot's distinct activities and the stream's stored process steps, emitting
findings: `confirms`, `missing_in_template` (an activity with no step), and
`missing_in_system` (a step no activity matches). Matching is deterministic
only — exact step id, or label equality after lowercasing and collapsing
whitespace. Synonyms, a thesaurus, embeddings and an LLM judge are slice 4, and
every finding says which matcher produced it, with confidence `1.0`, so a later
semantic candidate is never mistaken for a rule.

**No process means no comparison.** If the stream has no stored process,
findings are not "every step is missing in the system": the endpoint says there
is nothing to compare against. That is PB-073's lesson applied here.

**Findings are computed on read, not stored.** Persisting them is what triage
needs (slice 5), and a stored finding goes stale the moment the process is
edited. Until there is somewhere for a decision to live, computing from the
snapshot and the current process is the honest answer.

**Endpoints — `evidence_router.py`**, prefix `/api/v1/evidence`, behind the same
`gate_engagement_access` dependency the other routers use:

| Method | Path | Who |
|--------|------|-----|
| POST | `/{engagement_id}/event-log` | consultant — `require_consultant`, as the connector writes now do |
| GET | `/{engagement_id}` | any participant — list snapshots |
| GET | `/{engagement_id}/{snapshot_id}/findings` | any participant — conformance for that snapshot's stream |

The upload takes a JSON body (`streamType`, `filename`, `csv`), not multipart:
`python-multipart` is not a dependency and this slice does not add one.

**Not in this slice**, and not implied by it: no UI — the triage ground is slice
5 and a read-only list has no screen yet; no accept, reject, defer or merge; no
semantic matching; no change to `connectors_router`. The claim in the
architecture record that slice 1 "immediately lets apply stop re-calling the
system" was wrong, because that needs the Salesforce and Jira adapters to emit
Evidence v1, which is slice 3. That line is corrected in the same commit.

## Pillars

- P1 applies — This design before the edits, under the architecture record it implements.
- P2 applies — No new package. CSV parsing is `csv` from the standard library; the body is JSON, so no `python-multipart`.
- P3 gap — PB-103. No new span. Extraction and validation are named in the architecture record as spans this design will need, and the repository emits none; this slice does not add the first.
- P4 applies — Three test files: the adapter against a good CSV, missing headers, a blank activity, a blank case, a bad timestamp, both caps, equal timestamps, and case-key opacity; conformance as a pure function over confirms, missing both ways, label normalisation, an empty log and an empty process; the store end to end — upload, list, findings, a stakeholder refused the upload, a non-member 404, and cascade on engagement delete.
- P7 applies — FastAPI router with sync SQLModel sessions and `with get_session()`, Pydantic models for the contract, full type hints, no new dataclass model, no direct provider SDK call.
- P8 applies — Provenance is in the contract and in the snapshot row: system, source name, extract id, `extracted_at`, `extracted_by`. A snapshot cannot be stored without them.
- P9 n/a — No worker. A CSV is parsed in the request; extraction as background work arrives with the API adapters.
- P10 n/a — No LLM route. Deterministic rules only, by design, so this slice needs no routing home.
- P11 applies — The CSV is untrusted content. It is parsed with the stdlib reader, never evaluated; headers must match exactly; bytes and rows are capped; a malformed row refuses the upload rather than being repaired; and values are stored as data and only ever compared, never executed. Case identifiers are dropped at the adapter.
- P12 applies — No secret. A file adapter needs no credential, which is part of why PB-096 exists.
- P13 applies — No gate or test weakened. The upload adds a consultant gate and the router keeps the membership gate.
- P14 applies — The CSV fixtures in the tests are the baseline the matchers are measured against; they live in the test file so a change to them shows up in the diff rather than in a fixture nobody reads.
- P15 applies — "No process to compare" is not "every step missing". A deterministic match carries `matcher: "exact"` and confidence `1.0` so it is not confused with a future semantic candidate. A refused upload stores nothing, so a partial parse is never counted as a snapshot.
- P16 applies — A refused upload leaves no snapshot and says which row and which rule refused it, so the file can be fixed and re-sent. A snapshot is immutable, so a re-upload is a new one and the old provenance survives.

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` — One stored snapshot that validation reads, instead of each request re-calling a system or re-parsing a file.
- `two-owners-two-cadences` — The document declares `contract_version`, so an adapter and a matcher that ship apart can tell what they are holding.
- `validate-on-the-receiving-side` — Headers, caps and every row are checked at the adapter; nothing from the upload is trusted to be well-formed.
- `failure-mode-visibility` — A refusal names the row and the rule; an absent process is reported as nothing to compare rather than as a conformance result.
