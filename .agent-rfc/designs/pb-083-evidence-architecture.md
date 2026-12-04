---
status: active
scope:
  - .agent-rfc/designs/pb-083-evidence-architecture.md
---
# Evidence, validation, and triage — the architecture, not the build

**This record unlocks no code.** Its `scope` is itself on purpose: PB-083 is
"design only" in the build order (`docs/PRODUCT_BACKLOG.md` line 177 — decide
the adapter / validation / triage architecture before building more UI on
today's shapes). Every slice built against this record writes its own design
with its own gated scope and answers the pillars for its own code. PB-083 and
PB-096 stay Open.

## Problem

`connectors_router.py` is the whole of enterprise-system validation today, and
it does five jobs in one place: connection management, adapter calls
(`connector_clients.SAMPLERS`), matching, status assignment, and applying. That
is D-15. Four consequences matter for the architecture:

- **Evidence is one value per field.** Salesforce takes the latest non-empty
  value from `SELECT {field} FROM {obj} … LIMIT 5`; Jira the latest of ten
  issues. That shows a field exists. It says nothing about how the process
  runs, its variants, or its volumes.
- **Matching is syntactic.** `target_field in task_ids`, or `target_label`
  lowercased against task names. No synonyms, no thesaurus, no embeddings.
- **The mapping is pointed at the wrong thing.** A source field maps to a BPMN
  task. In reality fields and objects are **entities and attributes**
  (ontology), status values and transitions are **steps and sequence**
  (process), and aggregates are **measures** (teleology).
- **There is no triage.** Items are `ready` / `conflict` / `unmapped` and apply
  takes every `ready` one. Nothing can be accepted, rejected with a reason,
  deferred, or merged per item.

PB-084 (2026-11-25) closed the security half: a write is now derived from
stored mappings and the server's own sample, the four write paths require
consultant, and SOQL takes bare identifiers only. It deliberately left two
things to this record — allowlisting from real schema discovery, and decisions
that reference server-held findings by id instead of a posted payload — and it
accepted calling the system twice per import because there is nowhere to keep
a preview. That is the first thing this architecture fixes.

## Approach

Four layers, each with one job, in the order evidence moves through them.

**1 · Adapter layer (per system).** Knows the external system only: auth,
pagination, rate limits, schema discovery, PII redaction. Imports nothing from
the OTS artefact models, so adding ServiceNow or SAP (PB-095) means adding an
adapter and nothing else. Emits the contract below and never sees an artefact.

**2 · Canonical Evidence v1 (versioned).** The seam. Carries objects, fields
and relationships; picklist and status values; status transitions or event-log
rows as (case, activity, timestamp); counts and cycle times; and optional
redacted record samples. Versioned with a compatibility window, because
adapters and the matcher ship on different cadences
(`two-owners-two-cadences`).

**3 · Evidence store.** Snapshots with provenance — system, instance, query or
extract id, `extracted_at`, `extracted_by` — under a retention and redaction
policy, because the PO's answer in the backlog is that redacted samples are
stored. Re-running validation must not re-call the system; that is also what
removes PB-084's double call.

**4 · Validation layer.** Reads evidence plus artefacts and never calls a
system. Deterministic rules first, then semantic matchers add candidates with
confidence: entity and attribute against ontology class and property (labels,
SKOS thesaurus, embeddings, LLM judge); status transitions and event logs
against process steps and order (missing, extra, reordered); metrics against
teleology measures. Emits **Findings**: type (confirms, contradicts, missing in
template, missing in system, new candidate), confidence, explanation, and links
to the evidence and the artefact.

**5 · Triage ground.** A queue grouped by artefact, filtered by type,
confidence, stream, function unit and system, template beside system evidence.
Per finding: accept, reject with a reason, defer, merge; bulk accept above a
confidence threshold. An accepted finding becomes a draft change marked
*system-evidenced*, through the same change path as a human correction — not a
second write path. Declined matches feed back as learned non-synonyms.

### Files are a first-class source, not a fallback (PB-096)

Integration is optional because many engagements get no API access, so the
validation layer and the triage ground must work end to end from uploaded files
alone. File adapters sit in layer 1 beside Salesforce and Jira and emit the
same Evidence v1: event logs as CSV or XES, KPI spreadsheets, schema and
data-dictionary exports, redacted record samples. Nothing downstream of the
contract knows whether a snapshot came from an API or a file. That is the test
of whether the seam is real.

### What blocks what

The triage ground cannot be finished before the path it writes into exists:

- **PB-056** (versioned approvals) — an accepted finding is a new draft version.
- **PB-061** (mandatory rejection reason) — "reject with a reason" is that form.
- **PB-081** (audit coverage) — each triage decision is an audited event.
- **PB-077** / LLM routing — semantic matchers are specified to route through
  `models.yaml`, and `runtime/llm_gateway.py` is gone (PB-101), so there is no
  home for an LLM call to be routed through yet.

All four are Open. A build that ignores them produces a second, unversioned,
unaudited write path, which is the opposite of the point.

### Slice order this implies

1. **Evidence v1 contract + store, with one file adapter** (event-log CSV).
   Deterministic conformance findings only, read-only list. Lands without
   PB-056/061/081. **Built 2026-11-26** —
   `.agent-rfc/designs/pb-096-evidence-slice-1.md`.
   *Correction:* this entry first claimed the slice would "immediately let
   apply stop re-calling the system". It does not and could not: apply
   re-samples because no stored snapshot answers for a connector, and that
   needs Salesforce and Jira to emit Evidence v1, which is slice 3. The claim
   was wrong when written, not descoped.
2. **Remaining file adapters** (XES, KPI spreadsheets, schema exports,
   redacted samples) against the same contract. **Built 2026-12-01** —
   `.agent-rfc/designs/pb-096-evidence-slice-2.md`. A KPI spreadsheet is read
   as CSV: `.xlsx` would need `openpyxl` and that is an owner-visible
   dependency decision, not a detail of this slice.
3. **Salesforce and Jira re-expressed as adapters** emitting Evidence v1,
   including the schema discovery PB-084 left open; the current sampler retires.
   **Built 2026-12-04** — `.agent-rfc/designs/pb-083-evidence-slice-3.md`. This
   is where apply stopped re-calling the system, which slice 1's entry wrongly
   claimed for itself. Neither adapter has run against a real org or site.
4. **Semantic matchers** — after an LLM routing home exists.
5. **Triage ground** — after PB-056, PB-061 and PB-081.
6. **PB-095** ServiceNow and SAP adapters.

Each is its own slice with its own design, tests, and review.

## Pillars

Answered for the architecture. Every build slice answers them again for its
own code.

- P1 applies — This record is the requirement and design step the build order asks for before more UI is built on today's shapes.
- P2 applies — The layer boundary is the build architecture: adapters depend on the contract, never on artefact models, and the contract is versioned so the two sides ship apart.
- P3 gap — PB-103. Extraction, validation and each triage decision are the spans this design will need, and the repository emits none today.
- P4 applies — The contract is the test seam: a file adapter and an API adapter must be indistinguishable downstream, so validation is testable from fixture evidence with no system and no network.
- P7 applies — Existing stack only: FastAPI, SQLModel, Postgres for the store, Fuseki for the graph it matches against. No new runtime is proposed.
- P8 applies — Provenance is part of the contract, not telemetry bolted on: system, instance, extract id, `extracted_at`, `extracted_by` travel with every snapshot.
- P9 applies — Extraction and matching are background work, and production workers are Temporal or Celery; MemorySaver stays dev-only.
- P10 applies — Semantic matching is the first real LLM cost centre here, so it routes through `models.yaml` rather than calling a provider directly, and deterministic rules run first so the model is asked only what rules cannot settle. Blocked on PB-077 / a routing home.
- P11 applies — Evidence is untrusted external content. It is stored as data and never executed, redacted at the adapter, and a finding derived from it is a proposal a person accepts, never a write.
- P12 applies — Credentials stay with the adapter and the API environment. The store holds no credential, and an extract id is not a query with secrets in it.
- P13 applies — An accepted finding goes through the same versioned, audited change path as a human edit. A second write path that skips those gates would be a gate weakened, and is out of bounds.
- P14 applies — Fixture evidence is how validation is tested, so a re-pinned fixture changes what the matchers are measured against and needs the same drift discipline as a baseline.
- P15 applies — The finding types exist to keep "missing in the template" apart from "missing in the system", and confidence is carried rather than collapsed into ready/not-ready. "Not measured" is not "measured zero".
- P16 applies — Re-running validation reads the store instead of the system, so a system that cannot be reached blocks extraction only, and a rejected finding leaves the artefact as it was.

## Deviations

none

## Dependencies

No package is added by this record. The build depends on PB-056, PB-061,
PB-081 and an LLM routing home (PB-077 / PB-101), as set out above.

## Levers

- `two-owners-two-cadences` — Adapters and the matcher ship independently, so the Evidence contract is versioned with a compatibility window rather than changed in step.
- `single-source-of-truth` — One evidence store with provenance, read by validation and by re-runs, instead of each handler re-calling the system.
- `validate-on-the-receiving-side` — A triage decision names a server-held finding by id; the client never supplies what to write. This is the architecture PB-084's fix stands in for today.
