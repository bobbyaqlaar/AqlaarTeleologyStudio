---
status: active
scope:
  - services/templates/**
  - services/api/db_models.py
  - services/api/template_store.py
  - services/api/migrations/versions/f2b7c9d1e3a4_template_components.py
  - services/api/tests/test_template_*.py
  - services/api/tests/fixtures/templates/**
  - pyproject.toml
  - uv.lock
---
# Template component model — S1: metamodel, pattern library, axioms, projector

Parent approach note: `docs/superpowers/specs/2026-09-15-template-component-model-design.md`
(accepted 2026-09-15). Backlog: PB-082.

## Problem

Today's baselines are APQC activities emitted straight to a linear BPMN and to
activity-only OWL classes (`data/baselines/*/*.{bpmn,ttl}`). No component
model sits underneath. Nothing can hold entities, attributes, KPIs, goals or
real flows, and nothing can version or attribute a single element. The PO
decided (2026-09-15):

- the template components live in Postgres;
- they are authored as OTTR pattern instances;
- they project to RDF/OWL via maplib;
- OWL that the tables don't model goes into an axiom escape hatch.

S1 builds that foundation. It changes no current screen, route or baseline.

## Approach

**Library `services/templates/` — pure: no DB, no FastAPI**

- `patterns/ots.stottr` is the **one pattern catalog** (`http://ots.local/tpl/0.1/`).
  - **Node patterns:** Capability, Activity, Role, System, EntityType, Attribute, KPI, Goal.
  - **Edge patterns:** PartOf, Next, Decision, Input, Output, PerformedBy, UsesSystem, Relationship, Measures, Targets, SubtypeOf.
  - **Axiom patterns:** SubClassOf, EquivalentClass, DisjointWith, SomeValuesFrom, AllValuesFrom, InverseOf.
  - Every edge projects a direct triple *and* an edge node carrying the edge id, so element ids survive into RDF.
  - Patterns are OTS-authored, not copied from tpl.ottr.xyz, whose templates carry no licence statement.
- `patterns/metamodel.ttl` declares the `otsm:` vocabulary; `patterns/shapes.ttl` holds SHACL shapes for the *projected* graph.
- `catalog.py` loads the catalog through maplib `Model.get_templates()` and exposes signatures. Kinds, allowed edge endpoints and axiom phrases all come from the loaded catalog. A test parses `ots.stottr` so no pattern goes without a rule or phrase.
- `model.py` has dataclasses: Pack, Component, Attribute, Edge, Axiom.
- `axioms.py` holds the one `axiom_refs` function (store rows and validator both use it), `{{ref:<id>}}` placeholder substitution, and plain-language rendering.
- **maplib 0.20.26 deviates from OTTR** (found while building, 2026-09-15): `ottr:none` is emitted as an IRI, and an empty value passed into a nested template's parameter does not drop that instance. Patterns therefore use optional parameters only as direct triple objects, and conditional sub-structures (cardinality restrictions) are separate instances the projector emits only when a value exists. `test_template_patterns.py` enforces the rule; `shapes.ttl` rejects a half-emitted restriction.
- There is no `patterns` table: the catalog file is the only definition (`single-source-of-truth`); rows store pattern IRIs.
- `validate.py`: `validate_pack(pack, dependencies) -> list[PackIssue]` is the **one verdict** on a pack model (plus two store-only checks that need the database: dependency cycles across stored packs, and element-id collisions with other packs). It is used by the store (reject before write), the projector and the CLI. Checks:
  - duplicate keys;
  - unknown or mismatched pattern;
  - required and typed args;
  - dangling edge endpoints (pack or declared dependency packs);
  - endpoint kinds allowed for the edge;
  - `part_of` cycles;
  - axiom refs to missing elements;
  - unresolved `{{ref:<id>}}` placeholders;
  - Turtle that doesn't parse.
- `projector.py`: `project(pack, dependencies) -> rdflib.Graph`.
  1. Validate first.
  2. Build one polars DataFrame per pattern and expand with maplib.
  3. Substitute placeholders into `turtle` axioms and add them.
  4. Run SHACL through the existing `services/ingest/shacl_validate.validate_graph_shacl`.
  5. On any issue or violation, raise `ProjectionError`. Violations are mapped back to element ids via the IRI → id index.
  - Component IRIs are `http://ots.local/c/<id>`, from the immutable id, never the label.
- `pack_file.py` reads and writes JSON pack files (fixtures, CLI).
- `cli.py` is the `ots-templates` Typer app, registered in `pyproject.toml`:
  - `validate FILE`, `project FILE --out` — no DB;
  - `load FILE`, `project --pack ID --out` — DB.

  Every failure exits non-zero and names the element ids.

**DB (`services/api`)**

- `db_models.py` gains the tables below, created by migration `f2b7c9d1e3a4` (down revision `e1a2b3c4d5f6`):

  | Table | Columns |
  |-------|---------|
  | `template_packs` | id, name, layer, source, source_version, licence, attribution, version, status, timestamps |
  | `template_pack_dependencies` | |
  | `template_components` | id, pack_id, pattern, key, label, definition, args JSONB, source_ref; unique (pack_id, key) |
  | `template_attributes` | |
  | `template_edges` | id, pack_id, pattern, from_id, to_id, label, args, source_ref |
  | `template_axioms` | id, pack_id, anchor_id, form, pattern, args, turtle, plain_language, status, source_ref |
  | `template_axiom_refs` | axiom_id, ref_id — ref_id may be a component, attribute or edge id; the store enforces existence |

  Only the pattern IRI is stored; kind is derived from the catalog (`single-source-of-truth`). The pattern IRI records which pattern version instantiated the element.
- `template_store.py`:
  - `save_pack(session, pack, actor, expected_version)` validates against stored dependencies, then replaces the pack's rows in one transaction. Saving the same pack twice leaves identical rows. A stale `expected_version` is rejected. It returns `SaveResult(pack, written)`, the store's own verdict on whether anything was written (S2 review, `one-verdict`); `stored_version()` reads just the version.
  - Axiom refs are recomputed from args/placeholders by one function.
  - `load_pack` returns the pack model.
  - `delete_component` is refused while any edge or axiom ref points at the component.
  - Every save and delete writes an audit event (`template.pack_saved`, `template.component_deleted`) — the PB-081 direction.

**Explicitly deferred (named, with trigger):**

| Deferred item | Picked up in |
|---------------|--------------|
| Import of external OWL (IOF, VDI 3682, ISO 22400-2, 62264-2) and its OWL round-trip tests | S3 |
| `aligns_to` emission | S3 |
| OWL RL consistency check | S3 |
| Opaque-share budget | S3 |
| APQC capability-map import | S2 |
| Fuseki projection wiring | S2 |
| Engagement clone with lineage; Actor–Method fold-in | S7 |
| API routes and UI | S8 |

S1's own round trip is Postgres → model → projection, isomorphic to a golden Turtle of a mini P2P pack. The golden file was generated by the projector once, then reviewed triple by triple against the fixture before freezing (its header says so); it changes only on a deliberate pattern change, with the diff re-reviewed.

**Tests (in `services/api/tests`, the API gate CI lists)**

- `test_template_patterns.py` — the catalog loads; every node/edge/axiom pattern has its rule and phrase (parses `ots.stottr`).
- `test_template_projection.py` — no DB:
  - the mini P2P pack projects isomorphic to `mini-p2p.expected.ttl` and conforms to SHACL;
  - each broken variant fails with its specific issue code;
  - a forced SHACL violation raises with the offending id.
- `test_template_store.py` — Postgres, same harness as siblings:
  - save/load equality;
  - idempotent re-save;
  - stale version rejected;
  - an invalid pack writes no rows;
  - referenced-component delete refused;
  - cross-pack dependency edges resolve;
  - audit rows written.

**Dependencies:** `maplib==0.20.26` and `polars` are pinned in `pyproject.toml` (with `uv.lock` updated). They are wheel-only, about 100 MB. The API container doesn't import them in S1.

**Accepted risk (raised to PO 2026-09-15):** maplib declares `fastapi[standard]` as a dependency, which adds `fastapi-cli`, `fastapi-cloud-cli`, `sentry-sdk`, `uvicorn[standard]` and others to the lock. OTS never imports or starts them from template code; tracked as PB-097.

## Pillars

- P1 applies — this design, and `docs/superpowers/specs/2026-09-15-template-component-model-design.md` (the approach note the owner accepted) precede the code; the step plan was written retrospectively and is labelled as such.
- P2 applies — searched first: the projector reuses maplib's OTTR expansion rather than a hand-written one, SHACL is rdflib + pyshacl, and the catalog reuses the existing APQC capability maps.
- P3 gap — PB-103. Spans were not added in this slice; the template-conformance slice added them for the template model, and the rest of OTS is still open.
- P4 applies — pattern, projection, store, model and import tests, with the golden mini-P2P projection and the 60/60 baseline contract as behaviour pins.
- P7 gap — PB-102. The models were dataclasses here; the template-conformance slice converted them to Pydantic V2 and added an AST test that forbids new ones.
- P8 n/a — no telemetry wiring in this slice.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call on these paths.
- P11 applies — APQC PDFs and pack files are parsed as data; parser gaps are repaired visibly and reported, never executed.
- P12 applies — no credential is read or written; the store takes a session, not a DSN.
- P13 applies — `verify-baselines` reports equal / diff / not_comparable / missing_baseline separately rather than one pass/fail, and nothing was widened to make a comparison pass.
- P14 applies — the golden projection and the committed stream baselines are the pinned fixtures; both were re-pinned in the change that moved them.
- P15 applies — the four baseline statuses are distinct values, so "not comparable" can never read as "equal".
- P16 applies — a pack that fails validation is rejected with the failing element named; the store's row lock and dependent checks refuse rather than half-write.

## Deviations

none

## Dependencies

maplib==0.20.26 (direct), polars (transitive, pulled by maplib). Logged in PB-097: maplib also pulls fastapi[standard] and sentry-sdk.

## Levers

- `single-source-of-truth` — the pattern catalog is the one definition of patterns, kinds, edge rules and phrases; tables store pattern IRIs, not a copied kind enum.
- `pin-unremovable-duplicates` — edge rules and phrases keyed by pattern are pinned by a test that parses `ots.stottr`.
- `one-verdict` — `validate_pack` is the only structural verdict; SHACL checks the emitted graph (including opaque Turtle validate can't read), not the same ingredients again.
- `validate-on-the-receiving-side` — the store validates at save; Turtle fragments are parsed before they enter the graph; the CLI's file input goes through the same validator.
- `out-of-order-and-repeated` — replace-all save is idempotent; `expected_version` rejects stale writers.
- `guards-must-be-able-to-fail` — every validator and SHACL check has a test that forces its failure.
- `test-the-contract` — projection is asserted by graph isomorphism against a golden file; the store by reading rows back.
- `test-that-cannot-fail` — broken-pack tests create each violating element explicitly; the catalog test fails if a pattern has no rule.
- `failure-mode-visibility` — `ProjectionError` and CLI output name element ids; no silent skip of an axiom or pattern.
- `implemented-not-invoked` — `ots-templates` is a registered console script and is the real entrypoint in S1; API wiring is named as S8.
- `minimal-host-dependency` — maplib/polars are pure wheels, no JVM (Lutra rejected for that reason).
- `backlog-discipline` — the deferred items above are named with the slice that picks them up.
- `docs-match-behaviour` — SPECS §3.3/§4.1 gain the template tables and CLI in this change.
- `run-the-gates-ci-lists` — tests live in `services/api/tests`, the path the CI API job runs.
