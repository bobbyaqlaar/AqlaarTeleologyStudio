# Template component model — Approach Note (Design Spec)

**Date:** 2026-09-15  
**Status:** Approach accepted — open questions resolved by PO 2026-09-15. Each build slice (S1–S8) still gets its own design doc under `.agent-rfc/designs/` per process gates before code  
**Backlog:** PB-082 (root cause D-01), feeds PB-083, PB-086, PB-087, PB-090, PB-096  
**Evaluation:** `docs/PRODUCT_BACKLOG.md` → "Template sources evaluation 2026-09-15"

---

## Goal

Replace today's baselines — APQC activities emitted as a straight-line BPMN and as activity-only OWL classes — with **template packs made of typed components stored in Postgres**:

- nodes: capability, activity/function, entity, role/actor, system, KPI, goal;
- edges;
- attributes;
- functions with typed inputs and outputs.

Stakeholders can then recognise and correct four things:

- how work flows;
- the business terms and data;
- the measures;
- the goals.

The **existing APQC capability maps are re-used**, and the **MIT-licensed patterns** (VDI 3682, ISO 22400-2, DIN EN 62264-2, IOF) are woven into the same model, not bolted on beside it.

---

## Locked decisions (PO, 2026-09-15)

| Decision | Choice |
|----------|--------|
| System of record | **Postgres component catalog.** OWL/RDF (Fuseki), BPMN and SKOS are generated projections. |
| Authoring / import | **OTTR patterns.** Every component is an instance of a named pattern. Expansion to RDF via maplib (Python/Rust, Apache-2.0). |
| Engagement start | **Clone with lineage.** Components are copied into the engagement with `derived_from` + pack version. |
| First pack | **Re-use the existing capability maps** (13 industries) and add the MIT patterns into the same model. This note describes how. |
| Integration | System APIs are optional; evidence can come from files (PB-096). |

---

## 1. Metamodel: one pattern library, one table shape per pattern

OTS authors a small OTTR library (namespace `ots-tpl:`). Each OTS pattern **specialises** a source pattern and records that alignment, so interoperability is kept without exposing BFO or standards vocabulary to stakeholders.

| OTS pattern | Node / edge | Specialises (`aligns_to`) | Key arguments |
|-------------|-------------|---------------------------|---------------|
| `Capability` | node | APQC PCF element; IOF Core business process (alignment only) | key, label, definition, level, source id (PCF id) |
| `Activity` (function) | node | **VDI 3682 `Process`** | key, label, definition, performed-by (role), uses-system |
| `ActivityInput` / `ActivityOutput` | edge (activity → entity) | VDI 3682 `hasInput` / `hasOutput`, with `Product` / `Information` / `Energy` as the flow kind | activity, entity, flow kind, required |
| `Role` / `System` | node | VDI 3682 `ProcessOperator` / `TechnicalResource` | key, label, kind, function unit |
| `EntityType` | node | Fabric IQ entity type; IOF / DIN EN 62264-2 classes | key, label, definition, identifier property |
| `Property` | attribute | Fabric IQ property (`owl:DatatypeProperty`) | owner entity, name, datatype, unit, cardinality, is-key |
| `Relationship` | edge (entity → entity) | Fabric IQ relationship (`owl:ObjectProperty` + cardinality) | from, to, name, cardinality, attributes |
| `KPI` | node | **ISO 22400-2 KPI** (formula, elements, unit, timing, trend) — generalised beyond manufacturing | key, label, formula, unit, direction (higher/lower is better), elements |
| `Measures` | edge (KPI → activity \| capability \| entity) | ISO 22400-2 element references | — |
| `Goal` | node | OTS teleology (PB-090) | objective, KPI, baseline, target, horizon, owner |
| `PartOf` | edge | APQC hierarchy; VDI 3682 decomposition | parent, child, sequence hint |
| `Next` / `Decision` | edge | VDI 3682 predecessor/successor; BPMN gateway on projection | from, to, condition label |

**Tables** (as built in S1: `template_packs`, `template_pack_dependencies`, `template_components`, `template_attributes`, `template_edges`, `template_axioms`, `template_axiom_refs`; original sketch below):

- `template_packs` — id, name, layer, source, source_version, licence, attribution, status
- ~~`patterns`~~ — not a table (decided in S1): the pattern catalog file `services/templates/patterns/ots.stottr` is the single definition; rows store the pattern IRI
- `components` — id, pack, pattern, kind, stable key, label, definition, `args` JSONB, source_ref, version
- `component_attributes`
- `component_edges` — id, pack, pattern, kind, from, to, args, cardinality
- `component_axioms` — see §2
- `pack_dependencies` — a pack imports another pack's components

**Actor–Method is kept and folded in.** `actors` ≈ Role/System, `methods` ≈ Activity, `method_params` ≈ ActivityInput/ActivityOutput whose `concept_uri` becomes a reference to an `EntityType` component, and `process_steps` ≈ a flow over activities. That model already validates dataflow (an output feeds a later input) — exactly the VDI 3682 input/output dependency — so it becomes the engagement-side flow editor over components instead of a parallel model.

**Stable identity:** a component IRI is generated from its immutable id, never from its label, so renames never break references (edges, axioms, links, corrections, evidence findings).

---

## 2. Escape hatch for OWL the tables don't model

The typed tables cover the ~90% stakeholders touch:

- classes / entity types;
- datatype and object properties with domain, range and cardinality;
- subtypes and part-of;
- enumerations;
- identifiers.

Richer OWL found in IOF, VDI 3682, ISO 22400-2 and 62264-2 has **no dedicated column**:

- equivalent classes;
- `someValuesFrom` / `allValuesFrom` / `hasValue` restrictions;
- property chains;
- inverse / transitive / symmetric characteristics;
- disjoint unions;
- keys;
- general class axioms;
- rules.

That residue goes into `component_axioms`.

| Column | Meaning |
|--------|---------|
| `id`, `pack_id` | Owning pack (or engagement, after cloning) |
| `anchor_component_id` | The component the axiom is "about" (nullable for pack-level axioms) |
| `form` | `ottr` (preferred) or `turtle` (fallback) |
| `pattern_iri` + `args` | When `form = ottr`: an instance of a tpl.ottr.xyz OWL template (`owl/axiom`, `owl/restriction`, `owl/macro` namespaces) or an OTS wrapper around one. Arguments refer to **component ids**, not IRIs |
| `turtle` | When `form = turtle`: the raw fragment, with IRIs of OTS components replaced by `{{ref:<id>}}` placeholders at import |
| `plain_language` | Generated sentence shown to consultants, e.g. "Every Invoice refers to at least one Purchase Order" |
| `source_ref`, `status` | Provenance, and `active` / `needs-review` / `opaque` (couldn't be expressed as OTTR) |

The join table (`template_axiom_refs(axiom_id, ref_id)` as built) lists **every** element an axiom mentions — component, attribute or edge.

**Lifecycle rules**

1. **Import.**
   1. Parse the source OWL with rdflib.
   2. Map every construct the typed tables model into components, attributes and edges.
   3. Match the residue against a catalogue of tpl.ottr.xyz axiom/restriction patterns. Each match becomes an `ottr` axiom.
   4. Anything left stays a `turtle` axiom marked `opaque`.
   5. **Round-trip test** per source, e.g. IOF Core, VDI 3682 4.0.1, ISO 22400-2 1.4.2: import → project → graph-isomorphic to the source modulo blank nodes and annotations we deliberately drop. This asserts on the emitted artifact (`test-the-contract`), and the list of deliberate drops is written down.
2. **Edit.**
   - Stakeholders never see axioms.
   - Consultants see an "Advanced constraints" list, in plain language, on the anchor component.
   - `ottr` axioms are edited through the pattern's argument form.
   - `turtle` axioms are editable by the Administrator only (PB-080).
3. **Referential integrity.**
   - Deleting or merging a component that `component_axiom_refs` points to is blocked. The dependent axioms are listed for resolution: retarget, drop, or keep as `needs-review`.
   - Renames need nothing, because references are by id.
4. **Projection.**
   1. Emit the typed components.
   2. Expand the `ottr` axioms with maplib.
   3. Substitute placeholders into the `turtle` fragments.
   4. Validate with SHACL (reusing `services/ingest/shapes.ttl`), plus an OWL consistency check (OWL RL via `owlrl` by default; full DL reasoning optional, offline).
   5. A failure names the component and axiom ids that caused it.
5. **Clone.** Axioms are cloned with their anchor components and keep `derived_from`, like everything else.
6. **Budget.** A pack whose `opaque` share exceeds a threshold (e.g. 10% of axioms) is flagged at import. That is the signal to add an OTTR pattern, rather than letting raw Turtle become the real model.

---

## 3. Approach: existing capability maps + MIT patterns, woven together

### 3.1 Re-use the capability maps

> **Revised in S2 (2026-09-15, PO):** the importer **re-parses `ReferenceDocs`** (the caches are git-ignored). Telecom uses the committed APQC Telecom PCF 5.0.2 PDF, not eTOM. The stream default function unit is carried on the `Includes` edge (stream scope), not as a performed-by Role on the activity, because the same element can sit in two streams with different defaults. As built: `.agent-rfc/designs/template-component-model-s2.md`.

**Source:** the existing ingest caches `services/ingest/cache/apqc*.jsonl` (id, level, name, PCF id, description, parent, order, function unit, industry), plus `mapping/streams*.yaml` (value stream → PCF subtrees), `mapping/alignments/apqc-etom.yaml`, and `data/profiles/*.json`.

**Import mapping** (tabOTTR/bOTTR-style: one row → pattern instances):

| Cache field | Becomes |
|-------------|---------|
| Levels 1–3 | `Capability` nodes |
| Levels 4–5 | `Activity` nodes (functions) under their level-3 capability |
| `parent_id` | `PartOf` edge |
| `order` | `PartOf.sequence` hint only — **not** a `Next` edge, which removes today's fake linear flow |
| `function_unit` | ~~default `performed-by` Role~~ → the `Includes` edge's `functionUnit` (stream-scope default; see revision note) |
| `pcf_id`, framework, version | `source_ref` + pack attribution (APQC notice; per-industry licence check for IBM co-developed PCFs) |

- **Stable keys:** `apqc:{industry}:{pcf_id}`. Today's BPMN ids (`Task_4_1_1_1`) map deterministically from the hierarchy id, so existing engagements, links and connector mappings migrate through a lookup table.
- **Streams:** `streams_{industry}.yaml` becomes a `ValueStreamScope` pack element (a stream includes capability subtrees). Industry profiles become pack defaults (function-unit subset, streams).
- **eTOM (telecom):** the same importer over the MODA cache; `apqc-etom.yaml` alignments become cross-pack `aligns_to` edges.

Result: the 13 industries' capability maps exist as packs, identical in content to today, but correctly shaped as a hierarchy of capabilities and activities.

### 3.2 Add the MIT patterns as packs in the same catalogue

Each source is imported as its own pack, with licence and attribution recorded (MIT notice), and a version pinned to its w3id release:

| Pack | Source | Contributes |
|------|--------|-------------|
| `pattern-vdi3682` | hsu-aut VDI 3682 (4.0.1) | The Activity / Input / Output / Role / System pattern definitions (`aligns_to`), plus axioms. Vocabulary, not content |
| `kpi-iso22400-2` | hsu-aut ISO 22400-2 (1.4.2) | Manufacturing KPI components with formulas and elements, plus the KPI pattern definition |
| `entities-iec62264-2` | hsu-aut DIN EN 62264-2 | Equipment / material / personnel / operations entities (manufacturing packs depend on it) |
| `align-iof-core` | IOF Core (202603) | Mid-level alignment only; hidden from stakeholder views |
| `entities-iof-supplychain` | IOF supply chain domain | Supply-chain entities and relationships |
| `core-entities` (curated) | Seeded from schema.org (already in the thesaurus), Fabric IQ Playground samples (MIT), IOF Core terms | Cross-industry business entities: Party, Customer, Supplier, Product, Order, Invoice, Payment, Contract, Case, Asset, Employee |
| `core-kpis` (curated) | OTS catalogue on the generalised ISO 22400 KPI pattern | Non-manufacturing KPIs, e.g. DSO, perfect-order rate, cost per invoice, first-contact resolution, time to hire |

### 3.3 Weave packs together with **binding packs**

"Seamless" means the capability map, the entities, the KPIs and the flows are linked components, not separate libraries. A **binding pack** per industry (starting with `generic`) holds only cross-pack edges:

- `Activity —ActivityInput/Output→ EntityType` (e.g. *Process invoices* consumes Invoice and Purchase Order, produces Payment)
- `KPI —Measures→ Capability | Activity` (e.g. DSO measures *Manage accounts receivable*)
- `Role/System —performs/used-by→ Activity`
- `Goal —targets→ KPI` (templates for typical objectives)

**How bindings are produced:**

1. The **semantic matcher from PB-083's validation layer** proposes candidate links by comparing:
   - APQC definitions against entity definitions and KPI element names;
   - labels, SKOS synonyms and embeddings;
   - an LLM routed through `models.yaml`.
2. Each candidate carries a confidence score and an explanation.
3. A curator (Administrator, PB-080, or a named consultant) accepts or rejects candidates in the **same triage ground** that engagement evidence uses.
4. Accepted candidates become components of the binding pack.

This reuses one matcher and one triage UI for template curation and for enterprise evidence, instead of building two.

### 3.4 Reference flows on top of the woven model

APQC gives the hierarchy and VDI 3682 gives input/output dependencies; neither gives business flows. For each level-3 capability in a value stream's scope:

1. **Derive** a candidate order from dataflow: an activity whose output is another activity's input precedes it. Actor–Method already validates exactly this.
2. **Draft** decisions and handoffs with the LLM from the APQC definitions, e.g. "approve? yes/no", "three-way match fails".
3. **Curate** in triage.
4. **Store** as `Next` / `Decision` edges.
5. **Project** BPMN with lanes by `performed-by` role, and gateways from `Decision`.

The five cross-industry streams (O2C, P2P, C2M, H2R, T2R) come first.

### 3.5 Projections and engagements

- **Generators** (replacing `ingest/emitters/{ttl,bpmn,skos}.py` as the path to Fuseki and BPMN):
  - OWL/Turtle per engagement stream → Fuseki named graph;
  - BPMN per flow;
  - SKOS thesaurus;
  - Fabric IQ-compatible RDF/XML export of the entity ontology.
- Today's TTL/BPMN baselines are kept as **regression fixtures** during migration.
- **New engagement:** choose an industry → the packs it depends on are resolved → components are cloned with lineage (`derived_from`, pack version) → scope is set by value stream (PB-085 session plans narrow further).
- **Existing engagements:** migrated by mapping current BPMN element ids and Fuseki classes to the cloned components through the §3.1 lookup. `element_meta`, comments, goal links and connector data move onto the component ids.

---

## 4. Build slices (each: design doc → build → review passes → archive)

| # | Slice | Done when |
|---|-------|-----------|
| S1 | Metamodel tables, OTS OTTR pattern library, `component_axioms`, projector (Turtle + SHACL + OWL RL), maplib pinned | Round-trip test passes for a hand-built mini pack; projection fails loudly on a broken axiom |
| S2 | Import the 12 APQC capability maps (generic + 11 industries) and the APQC Telecom PCF, **re-parsed from `ReferenceDocs`**; stable keys; stream scopes | Every stream of generic + 11 industries equals its committed baseline (60/60); telecom reported not comparable; no `Next` edges from PCF order. **Fuseki wiring moved to S7** (PO, option A) — built 2026-09-15 |
| S3 | Import the MIT packs: VDI 3682, ISO 22400-2, 62264-2, IOF Core + supply chain, with licences | Per-source round-trip tests pass; `opaque` axiom share reported per pack |
| S4 | Curated `core-entities` + `core-kpis` | Consultant-reviewed lists in packs; Fabric IQ RDF/XML export opens in Ontology Playground |
| S5 | Matcher + triage ground (shared with PB-083) producing the `generic` binding pack | Activities in O2C/P2P scope have input/output entities and at least one KPI, each accepted in triage |
| S6 | Reference flows for O2C/P2P/C2M/H2R/T2R | BPMN projection shows lanes + gateways; consultant-verified |
| S7 | Engagement clone with lineage (**built 2026-12-30, PB-140, API only**) + migration of existing engagements (PB-168) + **Fuseki/app wiring of pack projections** (moved from S2; PB-167) | New and migrated engagements render Process / Ontology / Teleology from components; old ids (`Task_<code>`) resolve via the component `code` |
| S8 | UI on the new model: capability map → flow → step (D-04), entities view, KPIs/goals (PB-090) | Stakeholder walkthrough on a generic engagement is credible (demo script) |

---

### 4.1 How workshop corrections are made (direction for S8, with PB-086 / PB-088)

In the room the consultant drives and the stakeholders say what is wrong. The UI therefore optimises for *capturing a correction as it is said*, not for free-form diagram drawing.

| What the stakeholder says | Primary interaction (presenter view) | What is recorded |
|---------------------------|--------------------------------------|------------------|
| "We call that *Raise PO*" | Inline rename on the element | Correction `rename` → draft change to the engagement's cloned component |
| "We don't do this step" | Toggle **Not applicable here** (hidden from the flow, kept in lineage) | Correction `not_applicable` |
| "There's an approval before that" | **Insert step** between two steps (a `+` on the connector) | New Activity + `Next`/`Decision` edges, provenance `added in workshop` |
| "That happens after receiving, not before" | **Drag the step** to its new position in the flow or outline; keyboard alternative: *Move before / after…* | Correction `wrong_order` → rewired `Next` edges |
| "Finance does that, in SAP" | Drag onto a swim lane, or pick owner/system chips | `PerformedBy` / `UsesSystem` edge change |
| "An invoice always refers to a PO" | Draw a relationship between two entity cards (drag from one to the other) | `Relationship` edge / axiom proposal |
| "Not sure — check with IT" | **Park** | Parking-lot item linked to the element |

- **Drag-and-drop is used where position *is* the meaning:** ordering steps, moving a step to another lane, connecting two entities. It always has a keyboard/menu equivalent (`keyboard-and-screen-reader-operable`), plus undo.
- **Everything else is a direct control on the element:** rename, not applicable, owner, system, park. Those are faster to do while someone is talking.
- **Nothing edits the template.** Every gesture writes an attributed correction ("said by", PB-086) against the engagement's cloned components (S7), shown with its provenance badge (PB-087).
- **Undo is one click in the session.** The approved snapshot and new version rules (PB-056) apply at the gate, not per gesture.
- **Structural rework stays in the consultant view:** bulk re-parenting, or opening the full BPMN modeler (bpmn-js) after the session. Today that modeler already supports drag-and-drop for consultants. The Workshop presenter currently has only inline selects and free-text capture, and the ontology graph is view-only.

## 5. Risks and mitigations

| Risk | Mitigation |
|------|-----------|
| IOF / BFO formality leaks into stakeholder views | IOF is alignment-only (`aligns_to`, hidden); stakeholders see OTS pattern labels |
| ISO 22400-2 is manufacturing-only | Generalised KPI pattern; non-manufacturing KPIs curated in `core-kpis` |
| hsu-aut umbrella repo archived (2021) | Import from the per-standard repos; pin w3id versions; vendor copies with MIT notices |
| tpl.ottr.xyz templates carry no licence statement | OTS authors its own patterns. Reference tpl.ottr.xyz axiom templates by IRI only until licence is confirmed; don't redistribute copies |
| APQC industry PCFs co-developed with IBM have separate terms | Per-industry licence check recorded on each pack before it is published to engagements |
| maplib maturity / API churn | Pin the version; wrap it behind one `projector` module; round-trip tests catch regressions |
| Opaque axioms grow into a hidden second model | Opaque-share threshold at import; Administrator-only edits; plain-language rendering required |
| LLM-drafted bindings and flows look authoritative | Always triaged; provenance "AI-suggested → accepted by X" (PB-087) |

---

## 6. PO decisions on open questions (2026-09-15)

1. **Curator:** both — the Administrator (PB-080) and named "template curator" consultants can curate template packs and binding packs. Every curation decision is audit-logged (PB-081) with provenance on the component (PB-087).
2. **IOF alignment:** in v1. `align-iof-core` is imported in S3 as an alignment-only pack, hidden from stakeholder views.
3. **Fake flow removal:** confirmed. APQC order becomes a `PartOf.sequence` hint only. Migrated engagements drop the linear `precedes` chain (S2/S7); real flows arrive in S6.
