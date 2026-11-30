---
status: active
scope:
  - services/api/evidence_contract.py
  - services/api/evidence_tabular.py
  - services/api/evidence_event_shared.py
  - services/api/evidence_event_log.py
  - services/api/evidence_xes.py
  - services/api/evidence_kpi.py
  - services/api/evidence_schema.py
  - services/api/evidence_samples.py
  - services/api/evidence_router.py
  - services/api/db_models.py
  - services/api/migrations/versions/r120f2e3d4c5_evidence_sections.py
  - services/api/tests/test_evidence_event_log.py
  - services/api/tests/test_evidence_xes.py
  - services/api/tests/test_evidence_tabular.py
  - services/api/tests/test_evidence_store.py
---
# The remaining file adapters, on the same contract

Slice 2 of `.agent-rfc/designs/pb-083-evidence-architecture.md`: XES, KPI
spreadsheets, schema/data-dictionary exports and redacted record samples, each
emitting Evidence v1. Slice 1 built the contract, the store and the event-log
CSV adapter.

## Problem

PB-096 asks that an engagement with no system API reach validation and triage
from uploaded files alone. Slice 1 delivered one of the four file kinds the row
names. The other three have nowhere to go, and XES — the standard interchange
format for an event log, which is what a client's mining tool exports — cannot
be read at all.

Slice 1 also left two things that only become wrong once a second kind of
snapshot exists:

- The header, cap and row-refusal logic lives inside `evidence_event_log.py`.
  Three more tabular adapters would each need it, and four copies of a refusal
  rule is how two of them end up disagreeing.
- `GET /{id}/{snapshot_id}/findings` compares the snapshot's activities with
  the process. A snapshot with no event log has no activities, so today's code
  would answer "every step is missing in the system" for a KPI file. That is
  the same lie as PB-073, reached from a different direction.

## Approach

**Contract 1.1 — additive sections.** `metrics`, `schema_fields` and `samples`
join `events`, each defaulting to empty, and `EVIDENCE_CONTRACT_VERSION`
becomes `"1.1"`. A stored `1.0` snapshot stays readable and means exactly what
it meant: a document with the event-log section and no others. This is the
compatibility window the architecture record asks for, exercised rather than
asserted.

**One tabular reader — `evidence_tabular.py`.** `read_csv_rows` owns the byte
cap, the row cap, required-header matching (lowercased, trimmed, no alias
guessing), the too-few-columns refusal, and blank-row skipping, and raises
`EvidenceFileError`. Each adapter keeps only its own field rules. `EventLogError`
becomes `EvidenceFileError`, so there is one error type for a file that cannot
be read; `evidence_event_log.py` is refactored onto the shared reader and its
existing tests, including the exact refusal wording, must stay green.

**One event-document builder — `evidence_event_shared.py`.** CSV and XES
disagree about syntax and about nothing else: both yield (case, timestamp,
position, activity), and both must order by `(case, timestamp, position)`,
project each case to an opaque `case-N`, and stamp provenance the same way.
That belongs in one place, which is what lets XES reuse slice 1's storage and
its matcher without either changing. Timestamp parsing moves here from the CSV
adapter, since both formats need it.

**Four adapters**, none of which knows a table or an artefact:

- `evidence_xes.py` — XES XML to the same `events` section, so it reuses slice
  1's `evidence_events` storage and the existing conformance matcher
  unchanged. Only the parser is new. Untrusted XML, so: a byte cap, a refusal
  of any input containing a `DOCTYPE` before parsing (no DTD, no entity
  expansion), `xml.etree.ElementTree` with no external resolution, and the same
  per-row rules as the CSV adapter — a trace with no case id, an event with no
  `concept:name`, or an unparseable `time:timestamp` refuses the upload.
- `evidence_kpi.py` — a KPI export to `metrics`: `metric`, `value`, and
  optional `unit`, `period_start`, `period_end`. A value that is not a number
  refuses the row.
- `evidence_schema.py` — a data-dictionary export to `schema_fields`:
  `object`, `field`, and optional `type`, `nullable`, `relates_to`.
- `evidence_samples.py` — redacted record samples to `samples`: `object` plus
  the remaining columns as that record's values.

**Spreadsheets are read as CSV, not `.xlsx`.** `openpyxl` is not a dependency
and this slice does not add one, so a consultant exports the sheet first. That
is a real limitation and it is recorded in the review rather than implied away;
adding `.xlsx` is an owner-visible dependency decision, not a detail.

**Redaction is declared, never claimed.** The samples upload requires
`redactionDeclared: true` and refuses without it. The snapshot records
`redaction = "declared_by_uploader"` next to `extracted_by` and `extracted_at`,
so the trail says who asserted it and when. This slice does not detect or mask
anything: pattern-matching for identifiers would be false assurance. What it
does enforce are limits that are not redaction claims — a cap on records and a
refusal (never a truncation) of a value longer than the limit, because silently
shortening a value alters the evidence.

**`stream_type` becomes nullable.** An event log and a KPI belong to a stream;
a data dictionary and a record sample describe the client's systems and do not.
Forcing a stream onto them would store a fact nobody asserted. The uploads that
need one still require it.

**Findings answer honestly for a snapshot that is not an event log.** If the
snapshot carries no events, `compared` is false with a reason saying
conformance needs an event log — not a list of every step as missing in the
system.

**A new read: `GET /{engagement_id}/{snapshot_id}`** returns the stored
document, so what was uploaded can be read back section by section.

**Not in this slice:** no matcher for the new sections. Metrics would have to
match teleology measures, and the teleology row holds `goals`, `gaps`,
`ambitions` and `objectives[].statement` — all free text, with no measure
carrying a name, a unit or a target. Matching "Order cycle time 4.2 days"
against "Ship within SLA for 95% of standard orders" is semantic work on prose,
which is slice 4, and it first needs a product decision about introducing a
measure to the teleology model. Schema against ontology classes needs graph
reads and the same semantic layer. Also not here: no UI, no triage actions, no
connector change.

## Pillars

- P1 applies — This design before the edits, under the architecture record it implements.
- P2 applies — No new package. `csv` and `xml.etree.ElementTree` are stdlib; `.xlsx` is deliberately out rather than pulling `openpyxl`.
- P3 gap — PB-103. No new span; extraction is still untraced, as in slice 1.
- P4 applies — The shared reader's caps and header rules are tested once; each adapter is tested for its own field rules and refusals; the slice 1 adapter's existing tests must pass unchanged after the refactor; the store tests cover each new upload, the new read, a KPI snapshot getting "no event log" from findings rather than every step missing, a samples upload without the declaration, and a nullable stream.
- P7 applies — Sync SQLModel sessions, Pydantic models, full type hints, no new dataclass model, no direct provider SDK call.
- P8 applies — Provenance is unchanged and still required; `redaction` joins it on the snapshot for samples.
- P9 n/a — No worker. Parsing stays in the request, in a threadpool because the handlers are sync.
- P10 n/a — No LLM route; nothing here is semantic.
- P11 applies — Four untrusted file formats. Caps on bytes and rows everywhere, no alias guessing, a refusal rather than a repair, no cell echoed into an error, XML with DOCTYPE refused before parsing and no entity expansion, and sample values length-capped by refusal. Stored values are only ever compared, never executed.
- P12 applies — No secret. A file adapter needs no credential.
- P13 applies — No gate or test weakened. The slice 1 tests are kept and must pass through the refactor; the consultant gate covers every new upload.
- P14 applies — The fixtures for all four formats live in the test files, so a change to what the matchers are measured against shows up in the diff.
- P15 applies — "No event log in this snapshot" is not "every step missing". A `1.0` snapshot is not a `1.1` snapshot with missing data: it is a document that had one section. Declared redaction is not verified redaction and is labelled as declared.
- P16 applies — Every refusal leaves no snapshot and names the row and the rule, so the file can be fixed and re-sent. Snapshots stay immutable, so a re-upload is a new one.

## Deviations

none

## Dependencies

none

## Levers

- `parameterize-dont-clone` — One tabular reader for four adapters, rather than four copies of the cap and header rules.
- `two-owners-two-cadences` — `1.1` adds sections without invalidating a stored `1.0` document, and the version on the document says which it is.
- `validate-on-the-receiving-side` — Every format is checked at its adapter: headers, caps, types, and for XML the DOCTYPE, before anything is stored.
- `failure-mode-visibility` — A snapshot that cannot answer a question says so; it does not answer it wrongly.
