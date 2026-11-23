# Template component model S2 — Implementation Plan (retrospective)

> **Retrospective.** Written **after** S2 was built, for the same reason as the S1 plan: the conformance audit of 2026-09-15 found the repo's plan convention skipped. Tasks are listed as executed.

**Goal:** the 12 APQC capability maps (generic + 11 industries) plus the APQC Telecom PCF become template packs, re-parsed from committed `ReferenceDocs`, and are proven equal to today's committed baselines. Fuseki wiring is deferred to S7.

**Spec / design:**

- Approach note §3.1 revision + §4.
- `.agent-rfc/designs/template-component-model-s2.md`.
- Review: `.agent-rfc/reviews/template-component-model-s2.md`.

## Files (as built)

- Create:
  - `services/templates/scope.py`
  - `services/templates/importers/{__init__,apqc,baseline_check}.py`
  - `services/ingest/mapping/streams_telecom_pcf.yaml` (agent draft)
- Modify:
  - `ots.stottr` / `metamodel.ttl` / `shapes.ttl` (ValueStream, Includes, `code` / `level`)
  - `catalog.py` (`PartOf` → Activity allowed)
  - `validate.py` (function-unit catalog)
  - `cli.py` (`import-apqc`, `verify-baselines`, `draft-streams`)
  - `services/ingest/cli.py` (`_load_stream_mappings(path=)`)
  - `services/ingest/industry_agent/agent.py` (`_write_streams_yaml(path=)`)
- Tests: `services/api/tests/test_template_import_apqc.py`, `template_fixtures.py`, store additions.

## Tasks (as executed)

- [x] **1.** Probe: parse timings (Excel 0.1 s, PDF ~3 s), MODA dump coverage (83 pages → telecom decision), Telecom PCF parse (1,649 elements), baseline equivalence (every baseline = selection + its stream root).
- [x] **2.** Catalog additions; S1 golden unchanged.
- [x] **3.** Scope resolver.
- [x] **4.** Importer. Sources via `discover` + telecom; parsers reused; stream mappings; PartOf hierarchy; no Next edges. Parser-gap rows are repaired visibly (7 rows, 3 PDFs).
- [x] **5.** Telecom draft mapping via `propose_streams` through the widened agent writer.
- [x] **6.** Baseline contract check; CLI commands.
- [x] **7.** Tests, mutation checks, scratch-DB load of all 13 packs.
- [x] **8.** Three full review passes (11 / 5 / 0 findings); docs; backlog (PB-099, PB-100).
