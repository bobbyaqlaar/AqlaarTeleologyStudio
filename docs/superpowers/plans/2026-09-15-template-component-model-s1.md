# Template component model S1 — Implementation Plan (retrospective)

> **Retrospective.** This plan was written **after** S1 was built. The conformance audit of 2026-09-15 found that this repo's plan convention (`docs/superpowers/plans/`) had been skipped: only the process-gate design doc was written before code. It records the tasks as they were actually executed, so the slice has the same paper trail as every earlier one. It is not evidence of planning ahead.

**Goal:** Postgres component catalog + OTTR pattern catalog + OWL axiom escape hatch + projector (RDF + SHACL) + `ots-templates` CLI.

**Spec / design:**

- `docs/superpowers/specs/2026-09-15-template-component-model-design.md` (approach note).
- `.agent-rfc/designs/template-component-model-s1.md` (gate design).
- Review: `.agent-rfc/reviews/template-component-model-s1.md`.

## Files (as built)

- Create:
  - `services/templates/{__init__,model,catalog,axioms,validate,projector,pack_file,cli}.py`
  - `services/templates/patterns/{ots.stottr,metamodel.ttl,shapes.ttl}`
- Create: `services/api/template_store.py`, migration `services/api/migrations/versions/f2b7c9d1e3a4_template_components.py`.
- Modify: `services/api/db_models.py` (7 `template_*` tables), `pyproject.toml` / `uv.lock` (maplib, polars).
- Tests:
  - `services/api/tests/test_template_{patterns,projection,store}.py`
  - `fixtures/templates/mini-p2p.{json,expected.ttl}`

## Tasks (as executed)

- [x] **1.** Probe maplib: stOTTR parsing, signatures, blank nodes, optional handling. Found: `ottr:none` is emitted as an IRI, and there is no none-propagation into nested templates → authoring rule.
- [x] **2.** Pattern catalog, metamodel vocabulary, projection shapes.
- [x] **3.** Model, catalog loader, axiom helpers (`axiom_refs`, placeholders, plain language).
- [x] **4.** `validate_pack`: the single structural verdict.
- [x] **5.** Projector: DataFrames per pattern → maplib → rdflib → SHACL → `ProjectionError` with element ids.
- [x] **6.** Mini P2P fixture; golden Turtle generated once, reviewed triple by triple, frozen.
- [x] **7.** Tables + migration; `alembic check` shows no drift for `template_*`; downgrade/upgrade round trip.
- [x] **8.** Store: validated replace-all save, content-hash replay no-op, `expected_version`, row lock, dependent-pack re-validation, id-collision and dependency-cycle checks, audit.
- [x] **9.** CLI `validate` / `project` / `load`.
- [x] **10.** Tests + mutation checks; review passes 1–3 (16 / 2 / 0 findings); docs.
