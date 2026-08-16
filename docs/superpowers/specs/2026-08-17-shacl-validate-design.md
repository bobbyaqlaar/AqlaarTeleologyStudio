# SHACL Validate (Ingest + Class Runtime Gate) — Design Spec

**Date:** 2026-08-17  
**Status:** Implemented  
**Backlog:** PB-030 (SHACL shapes + `ots-ingest validate` SHACL pass; extended with class-field runtime gate + violation UI)  
**Builds on:** Plan §1.6 / `services/ingest/validate.py` (Python structural checks); unused `pyshacl` dependency  
**Related:** [SPECS.md](../../SPECS.md) (ingest pipeline; production SHACL previously post-v1 — this slice starts **class-field** runtime gate only)

---

## Goal

1. **Ingest:** Ship `shapes.ttl` and run **pySHACL beside** existing Python validate (labels / `functionUnit` / precedes acyclic / single root).  
2. **Runtime:** Hard-block ontology **class shape field** mutations that violate shapes.  
3. **Workshop-safe:** Links / thesaurus / other mutations stay writable; full-graph check via **Validate stream** + violation UI (warn / on-demand, not hard-block).

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Ingest model | **Beside** — Python keeps cycle + single-root; SHACL for class shapes |
| Shapes file | Single shared `services/ingest/shapes.ttl` |
| Runtime engine | **API gate** with `pyshacl` (not Fuseki-native SHACL) |
| Hard block | Class shape fields only (`rdfs:label`, `ots:functionUnit` enum / cardinality as shaped) |
| Soft / on-demand | Links, unlink, thesaurus map, AI accept — no hard SHACL block on write |
| Full graph check | Explicit **Validate stream** (API + UI panel) |
| Process / BPMN | Out of scope |
| Soft-fail ingest | Out of scope — validate fails closed (exit 1) |

---

## Gate model

```
Ingest TTL ──► Python checks ──► pyshacl(shapes.ttl) ──► OK | exit 1

Class PATCH ──► build candidate triples ──► pyshacl (class shapes)
              ──► OK → Fuseki write
              ──► FAIL → 422 + structured violations (no write)

Link / thesaurus / … ──► Fuseki write (unchanged auth/scope)
Validate stream ──► load graph ──► Python-relevant + pyshacl ──► 200 + violations[]
```

**Hard vs soft**

| Operation | SHACL |
|-----------|--------|
| `PATCH …/classes` (label / functionUnit) | **Hard** — 422 on violation |
| Create/update class if added later with those fields | **Hard** |
| Links, unlink, thesaurus map, AI suggestions accept | **Soft** — write allowed |
| `GET` or `POST …/validate` (stream) | Report only — list violations |

---

## Shapes content (minimum)

`services/ingest/shapes.ttl` targets OTS baseline OWL classes (`owl:Class` in `http://ots.local/ontology/`):

1. Every shaped class has ≥1 `rdfs:label`.  
2. `ots:functionUnit` when present is one of the shared enum values (same source of truth as `FUNCTION_UNITS` / `function_units.py`).  
3. Optional: leaf/process classes that carry `functionUnit` must have it (align with emit conventions — do **not** require `functionUnit` on stream root classes).

**Not in SHACL (stay in Python ingest):**

- `ots:precedes` acyclicity  
- Exactly one stream root class  

Document this split in `validate.py` module docstring and SPECS.

---

## Technical design

### Shared library

Prefer one callable used by ingest CLI and API, e.g.:

- `services/ingest/shacl_validate.py` — `validate_graph(graph: Graph) -> list[Violation]`  
- or `services/ingest/validate.py` extended with `validate_ttl_shacl` + exported violation type  

API may import from `services.ingest` (already a monorepo pattern for `function_units` / stream ids). Avoid duplicating shapes path.

**Violation shape (API + UI):**

```json
{
  "severity": "ClassUri",
  "path": "ots:functionUnit",
  "message": "…",
  "severity": "Violation"
}
```

Map pySHACL results into this list; drop empty noise.

### Ingest CLI

`ots-ingest validate`:

1. Existing `validate_ttl` Python checks.  
2. Then pySHACL against `shapes.ttl`.  
3. Print both; any problem → exit 1.  
4. Fix latent bug: define `OTS = Namespace("http://ots.local/ontology/")` in `validate.py` (currently referenced but undefined).

### Ontology API

| Endpoint | Behavior |
|----------|----------|
| `PATCH /api/v1/ontology/{eng}/{stream}/classes` | Before Fuseki write: validate **candidate** class triples (current class ± patch). On fail → `422` `{ "detail": "...", "violations": [...] }` |
| `POST /api/v1/ontology/{eng}/{stream}/validate` (new) | Load named graph (or equivalent export); run shapes (+ optional Python cycle/root if feasible on live graph); return `{ "valid": bool, "violations": [...] }` — **never** mutates |

Candidate validation strategy (locked preference):

- Fetch existing class properties from Fuseki (or use request payload as full intended state for patched fields).  
- Build a small RDF graph with that class (+ shapes).  
- Run pySHACL in a mode that does not require the entire engagement graph when only class-field constraints apply.  
- If full-graph is required for a given shape, document and use Validate stream for full check; hard gate still enforces field-level shapes on the candidate.

### Web UI

Ontology workspace:

- On class save **422**: show **Violations** panel (focus, path, message, short fix hint).  
- Toolbar **Validate stream** → call validate endpoint → same panel (warn styling; does not block other edits).  
- Links / thesaurus flows unchanged on success path; no modal hard-block.

---

## Docs / backlog

- Update [SPECS.md](../../SPECS.md): SHACL at ingest + class-field runtime gate; full production SHACL / Fuseki-native still later.  
- Update [UserManual.md](../../UserManual.md): Validate stream + what blocks class edit.  
- Archive **PB-030** when done; note extension (runtime class gate + UI) in archive evidence.  
- [CRITICAL_REVIEW](../../CRITICAL_REVIEW_2026-08-16.md) R23 / P-SHACL closed by this work.

---

## Out of scope

- Fuseki-native SHACL endpoint / reasoner.  
- Hard-blocking links / thesaurus / AI accept.  
- Process / Actor–Method / BPMN SHACL.  
- Soft-fail ingest.  
- Replacing Python cycle/root checks with SPARQL-in-SHACL.

---

## Done when

- [x] `services/ingest/shapes.ttl` exists; `pyshacl` wired.  
- [x] `ots-ingest validate` (generic + at least one industry) runs Python + SHACL green on current baselines.  
- [x] Bad class `functionUnit` / missing label → `422` + violations; no Fuseki write.  
- [x] Links still save without SHACL hard-block.  
- [x] Ontology **Validate stream** + violation UI shipped.  
- [x] `OTS` namespace bug fixed in `validate.py`.  
- [x] SPECS + UserManual updated; PB-030 archived.

---

## Spec self-review

- No TBDs on hard vs soft gate.  
- No contradiction with “workshop-safe” (hard only on class fields; full check on demand).  
- Scope = ingest B + class runtime + UI; not Fuseki-native or all-mutator hard-block.  
- Shared shapes file explicit; Python retains topology checks.
