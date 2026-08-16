# Workshop seed vocabulary (Schema.org + SKOS + Dublin Core) — Design

**Date:** 2026-08-16  
**Status:** Approved for planning (Approach 3)  
**Slice:** Workshop vocabulary first (critical-review / neurosymbolic path A)  
**Builds on:** Ontology thesaurus + `ots:mapsToConcept`; Fuseki named graphs; shared API libs (`stream_ids`, `fuseki_client`, `scope`)

---

## 1. Problem

OTS workshops already co-edit process OWL (APQC / eTOM spines) and map classes to industry SKOS thesauri. They lack a shared **enterprise identity / product / document** vocabulary, so interviews reinvent Org / Person / Product / Document locally and cannot align agent drafts to stable IRIs.

Reference diagrams in `data/reference/` describe the longer arc: agents **propose**, ontology **permits**. This design ships only the **seed vocabulary + hybrid promote** foundation. Deterministic OWL/RDFS Gate 2 validation is explicitly later.

## 2. Goals / non-goals

### Goals (v1)

- Curated **Schema.org** + **Dublin Core** seeds as SKOS thesauri (repo TTL, no live vocabulary HTTP).
- Workshops **map** process classes via existing thesaurus UX (`ots:mapsToConcept`).
- Consultants **Promote** a mapped seed into a **per-engagement seeds graph**; stream classes link with `owl:equivalentClass`.
- Baseline stream **reload** must not wipe promotions.
- DRY: extend existing Fuseki / ontology / web thesaurus paths only — no parallel loaders, DTOs, or UI kits.

### Non-goals (v1)

- OWL reasoner / SHACL Gate 2 (PreToolUse Pydantic + PostToolUse ontology).
- FIBO, GoodRelations, FOAF-as-primary, Wikidata, DBpedia.
- Wiring Ask / Reality / Workshop to seed promote (Ontology thesaurus panel only).
- A **separate** seed-maintainer agent.

### Later (backlog — merge into existing agent)

Extend the **industry-standards agent** (same family as ReferenceDocs / baseline sync; related PB-014) to also refresh `data/thesaurus/schema.ttl` and `data/thesaurus/dc.ttl` from published Schema.org / DCMI dumps. Offline/CI — not per workshop click.

## 3. Decisions locked

| Topic | Choice |
|-------|--------|
| Product slice | Workshop vocabulary (A), not validator spine first |
| Seed pack | Schema.org + SKOS + Dublin Core only |
| Binding model | Hybrid map + Promote |
| Graph layout | **Approach 3** — separate engagement seeds named graph |
| Vocabulary acquisition | Curated TTL in repo; no runtime API download |
| Seed refresh | Later job **merged into industry-standards agent** |

## 4. Architecture

### 4.1 Named graphs

| Graph | URI | Role |
|-------|-----|------|
| Stream process OWL | `urn:ots:engagement:{id}:stream:{stream}` | Industry baseline + workshop edits + `ots:mapsToConcept` + `owl:equivalentClass` links |
| Engagement seeds | `urn:ots:engagement:{id}:seeds` | Promoted `owl:Class` stubs only |
| Global thesaurus | `urn:ots:thesaurus:{framework}` | Existing APQC/eTOM/SID + new `schema`, `dc` |

Add `FusekiClient.seeds_graph_uri(engagement_id) -> str` beside `graph_uri`. Do not duplicate URI string builders elsewhere.

### 4.2 Seed files

| File | Content |
|------|---------|
| `data/thesaurus/schema.ttl` | SKOS `ConceptScheme` + concepts for Organization, Person, Product, SoftwareApplication, Order (minimal). Each concept: `skos:prefLabel`, `skos:inScheme`, `skos:exactMatch` → `https://schema.org/…` |
| `data/thesaurus/dc.ttl` | SKOS concepts for Document / Agent / creator / subject / created (DCMI), `skos:exactMatch` → `http://purl.org/dc/terms/…` (or elements where terms unavailable) |

Discovery: existing `list_thesauri()` / `ensure_thesaurus_loaded()` — drop files in `data/thesaurus/`; no second loader.

### 4.3 Promote semantics

1. Stream class must already `ots:mapsToConcept` the thesaurus concept (map first; promote second).
2. Resolve `skos:exactMatch` on that concept (fallback: concept URI if already a schema/dc IRI).
3. `INSERT` into seeds graph: `seedIri a owl:Class ; rdfs:label …` (label from SKOS prefLabel).
4. On stream graph: `INSERT { classUri owl:equivalentClass seedIri }`.
5. Idempotent: second promote is no-op if link + stub already exist.

**Demote:** remove `equivalentClass` for that seed from the stream class; if no class in any stream of the engagement still equates to `seedIri`, delete stub from seeds graph.

**Reload baseline:** `clear_graph` + load on **stream** URI only. Seeds graph untouched.

### 4.4 DRY / security constraints

- Reuse: `fuseki_client` (`_put_ttl`, `search_thesaurus`, `set_concept_mapping`, `fetch_graph`, `fetch_class`, `_classes_from_bindings`), `validate_stream`, `ConsultantDep` / `require_edit_element` / `_require_class_scope`, `ontologyService` + `apiFetch`, existing `ThesaurusPanel` chrome.
- No new vocabulary HTTP client; no new UI primitive files; no copy of `VALID_STREAMS` / graph URI helpers.
- Promote / demote: **consultant-only** at API; UI gated on consultant / `canEditAll`.
- Map remains function-scoped edit (existing).

## 5. API

| Method | Path | Auth | Notes |
|--------|------|------|-------|
| GET | `/api/v1/ontology/thesaurus/{framework}/search` | Actor | Unchanged; frameworks include `schema`, `dc` via disk |
| POST | `/api/v1/ontology/{engagement}/{stream}/concept-mapping` | Scoped edit | Unchanged |
| POST | `/api/v1/ontology/{engagement}/{stream}/seeds/promote` | Consultant + class scope | Body: reuse `ConceptMappingRequest` (`classUri`, `conceptUri`) |
| POST | `/api/v1/ontology/{engagement}/{stream}/seeds/demote` | Consultant + class scope | Same body |
| GET | `/api/v1/ontology/{engagement}/{stream}` | Actor | Extended response |

### Response model deltas

`OwlClassModel` / web `OwlClass`:

- `equivalentSeeds: list[str]` — IRIs linked via `owl:equivalentClass` that are seed types (present in engagement seeds graph and/or schema.org / dcterms IRIs).

`OntologyGraphResponse`:

- `seedClasses: list[OwlClassModel]` — from `fetch_graph(seeds_graph_uri)` using the same class binding parser (no fork).

## 6. Web UI

| Area | Change |
|------|--------|
| Framework list | Single shared `lib/constants/thesauri.ts` (or catalog-driven from `listBaselines().thesauri`) used by `thesaurus-panel` and `concept-picker` — remove duplicated `FRAMEWORKS` arrays |
| Types | `ThesaurusFramework` includes `schema` \| `dc` (or string union sourced from catalog) |
| `ontologyService` | `promoteSeed` / `demoteSeed` via `apiFetch` |
| `ThesaurusPanel` | When selected class has mapped `schema`/`dc` concept and seed not in `equivalentSeeds`: **Promote to engagement seeds**. If promoted: **Demote** |
| Canvas | Optional “Show seed types” using `seedClasses` — fold into existing list/legend; no new graph viewer component |

Ask / Reality / Workshop: out of v1.

## 7. Testing

| Level | Cases |
|-------|-------|
| API | Promote idempotent; demote removes orphan stub; `reload_baseline` on stream leaves seeds + `equivalentClass` intact |
| E2E | Map Schema.org concept → Promote → UI shows promoted state; re-open ontology after stream reload → `equivalentSeeds` still present |

Reuse existing Playwright / API test patterns; prefer extending consultant ontology flow or one focused `seed-promote` spec — no new e2e harness.

## 8. Documentation (implementation pass)

- `docs/SPECS.md` — thesaurus frameworks + seeds graph URI.
- `docs/UserManual.md` — Map then Promote for Schema.org / DC.
- `docs/PRODUCT_BACKLOG.md` — note under industry-standards / PB-014 family: refresh `schema.ttl` / `dc.ttl` (not a new agent PB).

## 9. Implementation sequence (for plan)

1. Seed TTL files + confirm `list_thesauri` surfaces them.
2. `seeds_graph_uri` + promote/demote + `fetch_class` / graph GET enrichment in `fuseki_client` / `ontology_router`.
3. Web constants DRY + types + `ontologyService` + ThesaurusPanel Promote/Demote.
4. API + E2E tests; SPECS / UserManual / backlog note.

## 10. Success criteria

- Consultant can search Schema.org / DC in thesaurus panel, map a class, promote once, and see `equivalentSeeds` survive stream baseline reload.
- No live calls to Schema.org or DCMI at runtime.
- No duplicate thesaurus loaders or framework constant lists after the change.
- Industry-standards agent remains the single future home for seed TTL refresh.
