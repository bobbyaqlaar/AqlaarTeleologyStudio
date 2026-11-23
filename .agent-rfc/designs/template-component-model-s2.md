---
status: active
scope:
  - services/templates/**
  - services/ingest/cli.py
  - services/ingest/industry_agent/agent.py
  - services/ingest/mapping/streams_telecom_pcf.yaml
  - services/api/tests/test_template_*.py
  - services/api/tests/template_fixtures.py
  - services/api/tests/fixtures/templates/**
---
# Template component model — S2: APQC capability maps as packs, re-parsed from ReferenceDocs

Parent approach note: `docs/superpowers/specs/2026-09-15-template-component-model-design.md`
(accepted 2026-09-15). Builds on S1 (`.agent-rfc/designs/template-component-model-s1.md`).
Backlog: PB-082, PB-099.

## Problem

S1 gave OTS a place to store template components, but no real content is in it. Today's capability content (APQC PCF hierarchies plus stream mappings) only reaches the app as generated baseline files, `data/baselines/{industry}/{stream}.{ttl,bpmn}`. Those were emitted from ingest caches that are git-ignored, so a clean clone or CI cannot rebuild them.

PO decisions (2026-09-15):

- **Source.** S2 re-parses `ReferenceDocs` directly: the cross-industry PCF Excel plus the 11 industry PCF PDFs.
- **Telecom.** Telecom uses the committed APQC Telecom PCF 5.0.2 PDF. The committed MODA dump has only 83 of ~17k eTOM pages.
- **Fuseki wiring moves to S7** (option A). The running app keeps reading today's baselines until engagements clone from packs.

## Approach

**Catalog additions (`ots.stottr`, pattern namespace unchanged — additive only):**

- `ValueStream` node (kind `value_stream`): key, label, definition, sourceRef.
- `Includes` edge, ValueStream → Capability | Activity.
  - Args: `sequence` (integer), `functionUnit` (string), `maxLevel` (integer), all required.
  - The function-unit default belongs to the *stream scope*, exactly as in today's `streams*.yaml`, not to the element. The same PCF element can sit in two streams with different defaults.
- Optional `code` (PCF hierarchy id, e.g. `4.1.1.1`) and `level` on both Capability and Activity.
  - `code` is the deterministic bridge to today's BPMN ids (`Task_4_1_1_1`) for S7 migration.
- Metamodel: `otsm:ValueStream`, `otsm:includes`, `otsm:IncludesEdge`, `otsm:code`, `otsm:maxLevel`.
- Shapes: `ValueStream` joins the labelled-node shape, and an `includes` target must be a Capability or an Activity.
- The S1 mini fixture uses none of these, so its golden projection must not change (asserted).

**Scope resolution (`services/templates/scope.py`)** — the one definition of "what a stream contains":

- `resolve_stream(pack, stream_key)` walks from each `Includes` root down `PartOf` children to the edge's `maxLevel`.
- It returns `(component, functionUnit)` in PCF code order.
- It is used by the baseline check now, and by engagement cloning in S7.

**Importer (`services/templates/importers/apqc.py`):**

- **Sources.** `reference_sources()`:
  - generic → the cross-industry PCF Excel;
  - the 11 industries → `services.ingest.industry_agent.discovery.discover` (reused, not re-listed);
  - telecom → the committed Telecom PCF PDF (the one source the agent deliberately excludes).
  - The PCF version is read from the file name.
- **Parsing** reuses `services.ingest.parsers.apqc_xlsx` / `apqc_pdf`. No cache is read or written.
- **Stream mappings:**
  - generic → `mapping/streams.yaml`;
  - industries → `mapping/streams_{slug}.yaml`;
  - telecom → new `mapping/streams_telecom_pcf.yaml`, drafted once by the industry agent's `propose_streams` and written through its existing draft writer (widened with an optional target path). It carries the `AGENT-GENERATED DRAFT` marker and is flagged for consultant review.
  - The eTOM-based `streams_telecom.yaml` is untouched — today's telecom baselines still use it.
- **`build_pack(source, elements, mappings)` → `ImportResult(pack, warnings)`**, pack `apqc-{slug}`:
  - layer `core` for generic, `industry` otherwise; status `draft`.
  - licence notes the APQC terms plus the per-industry "verify IBM co-developed terms before publishing" check. Attribution is APQC's prescribed sentence.
  - Levels 1–3 → `Capability`, levels 4–5 → `Activity`.
  - id `apqc.{slug}.{code}`, key `apqc:{slug}:{code}`, sourceRef `APQC PCF v{version} {code} (PCF ID n)`.
  - `PartOf` child → parent with `sequence` = PCF order.
  - One `ValueStream` per mapped stream, and `Includes` edges from it to each subtree root (a bare `"5"` prefix resolves to element `5.0`).
  - **No `Next` edges.** PCF order is a sequence hint only (PO decision).
  - A mapping whose prefix matches no element, or a non-APQC subtree, raises `ImportFailure` naming the stream and prefix. It is never skipped.
  - **Parser gaps (found while building):** 7 rows across 3 PDFs name a parent the PDF parser did not capture (consumer products `13.4.3`, consumer electronics `11.1.3.3`, healthcare provider `3.9`). Each is attached to its nearest existing ancestor. The `PartOf` edge's `sourceRef` says so, and `build_pack` returns it in `ImportResult.warnings`, which the CLI prints. A row with no existing ancestor at all fails the import.
  - Malformed mapping YAML and unparseable reference files become `ImportFailure` naming the file (the loader is ingest's `_load_stream_mappings`, widened with an explicit `path`). `--all` reports every failing source and exits non-zero.

**Contract check (`services/templates/importers/baseline_check.py`)** — one function used by the CLI and the tests:

- For an industry, the committed `data/baselines/{slug}/{stream}.ttl` classes (label, `ots:functionUnit`) must equal, as a multiset, the resolved stream scope (label, functionUnit) plus the stream's root class (the ValueStream).
- Today every one of the 60 (industry × stream) baselines for generic + 11 industries matches that rule when re-parsed (probe, 2026-09-15). The check proves the packs carry today's content without the caches.
- Telecom is excluded by design (its committed baseline is eTOM), and the result says so rather than reporting a pass.

**CLI (`ots-templates`):**

- `import-apqc (--industry SLUG | --all) [--out-dir DIR] [--load] [--update]`
  - Parse → build → validate. Writes pack JSON files and/or saves to Postgres.
  - `--update` saves over an existing stored pack using its current version; a concurrent change still fails stale.
- `verify-baselines (--industry SLUG | --all) [--baselines-dir DIR]`: prints one line per industry × stream with scope counts, exits non-zero on any mismatch or missing baseline, and names telecom as "not comparable (eTOM baseline)".
- `load` / `import-apqc --load` say whether they **wrote** ("stored at version N") or found an identical stored pack ("unchanged — identical to stored version N").
- `draft-streams --industry telecom`: writes the draft mapping only if absent or still marked draft.

**Explicitly deferred:**

| Deferred item | Picked up in |
|---------------|--------------|
| Fuseki / app wiring of pack projections; Actor–Method fold-in; `Task_*` id migration | S7 |
| eTOM pack (needs the full MODA export committed) | Later; backlog note |
| Consultant review of the telecom draft mapping | Before telecom is published |
| Entity, KPI and flow packs | S3–S6 |

**Tests (`services/api/tests`):**

- `test_template_import_apqc.py`:
  - generic pack valid, counts equal parsed elements + streams, no `Next`/`Decision` edges;
  - each non-L1 element has exactly one `PartOf`, ids/keys/sourceRef formats hold;
  - projection passes SHACL;
  - the baseline check is EQUAL for all 5 streams of generic **and every industry PDF**, with each PDF parsed once per module;
  - telecom pack valid, mapping carries the draft marker, and the check reports it not comparable;
  - a mapping with an unknown prefix raises `ImportFailure`;
  - a tampered baseline makes the check report DIFF — the check can fail.
- Store: the generic pack saves, reloads identical, and re-saves as a no-op (Postgres).
- `test_template_patterns.py` keeps passing unchanged (new patterns get rule homes).

## Pillars

- P1 applies — this design and the owner's choices (re-parse the reference docs; the telecom PCF PDF; Fuseki wiring deferred to S7) precede the code.
- P2 applies — the importer extends the S1 catalog and CLI rather than adding a second import path; the stream resolver is one module both the CLI and the store use.
- P3 gap — PB-103, as in S1: spans came with the template-conformance slice.
- P4 applies — importer, baseline-comparison and scope-resolver tests; the 60/60 baseline equivalence is the pin that says a re-parse changed nothing.
- P7 gap — PB-102, as in S1.
- P8, P9 n/a — no telemetry wiring, no orchestration.
- P10 applies — the draft stream mapping is produced by the industry agent through the existing gateway path and is written as an explicitly labelled AGENT-GENERATED DRAFT for review, never used unreviewed.
- P11 applies — the PCF PDF is data: parsed, never executed, and the seven parser-gap rows are repaired with a visible warning rather than silently dropped.
- P12 applies — no credentials.
- P13 applies — `verify-baselines` keeps its four statuses; the parser gaps are declared, not papered over.
- P14 applies — the committed stream baselines are the fixture; equivalence is asserted against them.
- P15 applies — a draft mapping is labelled as a draft in the file itself, so it cannot read as a reviewed one.
- P16 applies — an unparseable row is reported and attributed to its nearest ancestor rather than dropped, so a gap is visible in the output.

## Deviations

none

## Dependencies

none — S2 adds no package beyond S1's.

## Levers

- `search-before-writing` — parsers, industry discovery, `propose_streams` and the draft-mapping writer are reused; nothing re-parses PCF structure or re-lists industries.
- `parameterize-dont-clone` — the agent's `_write_streams_yaml` gains an optional path instead of a second writer.
- `single-source-of-truth` — stream scope semantics live in `scope.py` (one resolver); function-unit defaults stay in the stream mappings.
- `test-the-contract` — packs are checked against the committed baseline TTL artifacts, not against the importer's own intermediate lists.
- `test-that-cannot-fail` — a tampered baseline must produce DIFF; an unknown prefix must raise.
- `ambiguous-signals` — telecom is reported "not comparable", never counted as a pass.
- `aggregates-name-their-scope` — CLI lines state industry, stream and counts compared.
- `minimal-host-dependency` — parsing needs only committed `ReferenceDocs` and existing Python deps; no network, no cache.
- `environment-parity` — the same import runs on a clean clone and in CI, because the caches are no longer an input.
- `implemented-not-invoked` — `import-apqc` / `verify-baselines` are registered commands; app wiring is named for S7.
- `backlog-discipline` — the deferrals above are named with their slice.
- `docs-match-behaviour` — SPECS §3.4, the approach note (§3.1: function unit sits on the stream scope, not the activity) and the backlog are updated in the same change.
