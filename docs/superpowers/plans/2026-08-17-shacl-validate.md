# SHACL Validate (Ingest + Class Runtime Gate) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Shared `shapes.ttl` + pySHACL beside Python ingest validate; hard-block ontology class field writes; Validate stream + violation UI for workshop-safe full checks.

**Architecture:** One shapes file and one `validate_graph_shacl` helper used by `ots-ingest validate` and ontology API. Class PATCH builds a candidate class graph and hard-fails with 422 + `violations[]`. Links stay soft; `POST …/validate` reports full-graph issues. Ontology workspace shows a Violations panel and a Validate stream control.

**Tech Stack:** Python, rdflib, pyshacl, FastAPI, Next.js, existing ontology workspace.

**Spec:** `docs/superpowers/specs/2026-08-17-shacl-validate-design.md`

## Global Constraints

- Ingest = Python topology (precedes cycle, single root) **beside** SHACL class shapes — do not drop Python checks.
- Hard SHACL block **only** on class shape fields (`rdfs:label`, `ots:functionUnit`).
- Links / thesaurus / AI accept: **no** hard SHACL block on write.
- Single shapes file: `services/ingest/shapes.ttl`.
- API gate with pyshacl — **not** Fuseki-native SHACL.
- Fix `OTS` Namespace missing in `services/ingest/validate.py`.
- Function-unit enum source of truth: `services/api/function_units.py` (`FUNCTION_UNIT_IDS`).

---

## File map

| File | Role |
|------|------|
| `services/ingest/shapes.ttl` | SHACL shapes (label + functionUnit) |
| `services/ingest/shacl_validate.py` | Shared Violation model + `validate_graph_shacl` |
| `services/ingest/validate.py` | Fix `OTS`; call SHACL after Python checks |
| `services/ingest/cli.py` | Already loops TTL — no flag changes required |
| `services/ingest/tests/test_shacl_validate.py` | Unit tests for shapes + helper |
| `services/api/ontology_router.py` | Hard gate on PATCH classes; `POST …/validate` |
| `services/api/models.py` | Violation + validate response models |
| `apps/web/lib/api/backend.ts` | Parse 422 `detail` object with `violations` |
| `apps/web/lib/api/ontology-service.ts` | `validateStream`; typed updateClass errors |
| `apps/web/components/ontology/shacl-violations-panel.tsx` | Violation list UI |
| `apps/web/components/ontology/ontology-workspace.tsx` | Wire panel + Validate stream + save 422 |
| Docs + backlog | SPECS, UserManual, PRODUCT_BACKLOG → ARCHIVE |

---

### Task 1: Shapes + shared pySHACL helper + ingest wire-up

**Files:**
- Create: `services/ingest/shapes.ttl`
- Create: `services/ingest/shacl_validate.py`
- Create: `services/ingest/tests/test_shacl_validate.py`
- Modify: `services/ingest/validate.py`

**Interfaces:**
- Produces:
  - `shapes_path() -> Path` → `services/ingest/shapes.ttl`
  - `@dataclass ShaclViolation: focus: str; path: str; message: str; severity: str = "Violation"`
  - `validate_graph_shacl(graph: Graph, shapes: Graph | None = None) -> list[ShaclViolation]`
  - `validate_ttl(path) -> list[str]` still returns string problems; includes SHACL messages prefixed `shacl: `

- [ ] **Step 1: Write failing unit tests**

```python
# services/ingest/tests/test_shacl_validate.py
from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace

from services.ingest.shacl_validate import validate_graph_shacl

OTS = Namespace("http://ots.local/ontology/")


def _class_graph(*, label: str | None, unit: str | None) -> Graph:
    g = Graph()
    uri = OTS.TestClass
    g.add((uri, RDF.type, OWL.Class))
    if label is not None:
        g.add((uri, RDFS.label, Literal(label, lang="en")))
    if unit is not None:
        g.add((uri, OTS.functionUnit, Literal(unit)))
    return g


def test_missing_label_fails():
    v = validate_graph_shacl(_class_graph(label=None, unit="sales"))
    assert any("label" in x.message.lower() or "label" in x.path.lower() for x in v)


def test_invalid_function_unit_fails():
    v = validate_graph_shacl(_class_graph(label="Ok", unit="not_a_unit"))
    assert v


def test_valid_class_passes():
    assert validate_graph_shacl(_class_graph(label="Ok", unit="sales")) == []
```

- [ ] **Step 2: Run tests — expect FAIL (module missing)**

Run: `cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && uv run pytest services/ingest/tests/test_shacl_validate.py -v`  
Expected: import / collection failure for `shacl_validate`

- [ ] **Step 3: Add `shapes.ttl`**

Create `services/ingest/shapes.ttl` with NodeShapes that:

- Target `owl:Class`
- Require `rdfs:label` minCount 1
- When `ots:functionUnit` present: `sh:in` list = all `FUNCTION_UNIT_IDS` (sales … networks)
- Do **not** require `functionUnit` on every class (roots have none)

Embed the `sh:in` list explicitly (same strings as `function_units.py`). Comment in file: keep in sync with `FUNCTION_UNIT_IDS`.

- [ ] **Step 4: Implement `shacl_validate.py`**

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pyshacl import validate as pyshacl_validate
from rdflib import Graph


@dataclass(frozen=True)
class ShaclViolation:
    focus: str
    path: str
    message: str
    severity: str = "Violation"


def shapes_path() -> Path:
    return Path(__file__).resolve().parent / "shapes.ttl"


def load_shapes() -> Graph:
    g = Graph()
    g.parse(shapes_path(), format="turtle")
    return g


def validate_graph_shacl(
    data_graph: Graph, shapes: Graph | None = None
) -> list[ShaclViolation]:
    shapes_graph = shapes if shapes is not None else load_shapes()
    conforms, report_graph, _ = pyshacl_validate(
        data_graph,
        shacl_graph=shapes_graph,
        inference="rdfs",
        abort_on_first=False,
        meta_shacl=False,
    )
    if conforms:
        return []
    # Map report_graph ValidationResult nodes → ShaclViolation
    # (use SH namespace resultMessage / focusNode / resultPath)
    ...
```

Fill mapping fully (no stub). Prefer readable focus/path URIs via `str(...)`.

- [ ] **Step 5: Fix `validate.py` + wire SHACL**

```python
from rdflib import OWL, RDF, RDFS, Graph, Namespace
from services.api.function_units import FUNCTION_UNITS
from services.ingest.shacl_validate import validate_graph_shacl

OTS = Namespace("http://ots.local/ontology/")

def validate_ttl(path: Path) -> list[str]:
    problems: list[str] = []
    graph = Graph()
    graph.parse(path, format="turtle")
    # ... existing Python checks unchanged ...
    for v in validate_graph_shacl(graph):
        problems.append(f"shacl: {v.focus} {v.path}: {v.message}")
    return problems
```

Update module docstring: Python = cycle/root; SHACL = label/functionUnit.

- [ ] **Step 6: Run unit tests — expect PASS**

Run: `uv run pytest services/ingest/tests/test_shacl_validate.py -v`  
Expected: PASS

- [ ] **Step 7: Smoke ingest validate**

Run: `uv run ots-ingest validate --industry generic`  
Expected: all `*.ttl` OK (exit 0). If SHACL fails on real baselines, tighten shapes (do not require functionUnit on roots) until green, then re-run.

- [ ] **Step 8: Commit** (when user asks, or per execution mode)

```bash
git add services/ingest/shapes.ttl services/ingest/shacl_validate.py \
  services/ingest/validate.py services/ingest/tests/test_shacl_validate.py
git commit -m "feat(ingest): SHACL shapes beside Python TTL validate"
```

---

### Task 2: Ontology API — class hard gate + Validate stream

**Files:**
- Modify: `services/api/models.py`
- Modify: `services/api/ontology_router.py`
- Create: `services/api/tests/test_ontology_shacl.py` (candidate graph helper tests; router tests if FastAPI TestClient already used — otherwise unit-test the candidate builder)

**Interfaces:**
- Consumes: `validate_graph_shacl`, `ShaclViolation`
- Produces:
  - `ShaclViolationModel` / `OntologyValidateResponse`
  - `_candidate_class_graph(uri, label, function_unit) -> Graph`
  - `POST /{engagement_id}/{stream_type}/validate` → `{ valid, violations }`
  - `PATCH …/classes` → 422 `{ "detail": { "message": str, "violations": [...] } }` on SHACL fail

- [ ] **Step 1: Add models**

```python
class ShaclViolationModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    focus: str
    path: str
    message: str
    severity: str = "Violation"

class OntologyValidateResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    valid: bool
    violations: list[ShaclViolationModel]
```

- [ ] **Step 2: Candidate graph helper + hard gate in `update_class`**

Before `fuseki.update_class`:

1. Resolve intended `label` / `function_unit` (payload overrides; else fetch current class fields from Fuseki/list).
2. Build small `Graph` with one `owl:Class`, label, optional functionUnit.
3. `violations = validate_graph_shacl(candidate)`
4. If violations: `raise HTTPException(422, detail={"message": "SHACL validation failed", "violations": [asdict...]})`
5. Else existing write path.

Do **not** wrap `create_link` / thesaurus routes.

- [ ] **Step 3: Add validate endpoint**

```python
@router.post("/{engagement_id}/{stream_type}/validate", response_model=OntologyValidateResponse)
async def validate_ontology_stream(...):
    # Export or reconstruct graph from fuseki class list into rdflib Graph
    # Run validate_graph_shacl; return valid + violations
```

Prefer: pull classes via existing Fuseki list API used by GET ontology, add each as owl:Class + label + functionUnit triples. Skip precedes/cycle in runtime validate unless cheap — spec allows shapes-focused validate stream; document if Python topology skipped at runtime.

- [ ] **Step 4: Unit test candidate fail/pass**

```python
def test_candidate_invalid_unit_has_violations():
    from services.api.ontology_router import _candidate_class_graph  # or shared helper module
    ...
```

If importing private helper is awkward, put `_candidate_class_graph` in `services/ingest/shacl_validate.py` as `build_class_candidate_graph(...)`.

- [ ] **Step 5: Run tests**

Run: `uv run pytest services/ingest/tests/test_shacl_validate.py services/api/tests/test_ontology_shacl.py -v`  
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add services/api/models.py services/api/ontology_router.py services/api/tests/test_ontology_shacl.py
git commit -m "feat(api): SHACL hard-gate ontology class updates; validate stream"
```

---

### Task 3: Web — violations panel + Validate stream

**Files:**
- Modify: `apps/web/lib/api/backend.ts`
- Modify: `apps/web/lib/api/ontology-service.ts`
- Create: `apps/web/components/ontology/shacl-violations-panel.tsx`
- Modify: `apps/web/components/ontology/ontology-workspace.tsx`
- Types: extend `apps/web/lib/types` if needed for `ShaclViolation`

**Interfaces:**
- Consumes: 422 detail `{ message, violations }`; `POST …/validate`
- Produces: panel props `violations: ShaclViolation[]`; workspace state

- [ ] **Step 1: Extend `BackendApiError`**

```typescript
export class BackendApiError extends Error {
  readonly status: number;
  readonly violations?: ShaclViolation[];

  constructor(message: string, status = 0, violations?: ShaclViolation[]) {
    super(message);
    this.name = "BackendApiError";
    this.status = status;
    this.violations = violations;
  }
}
```

In `apiFetch` error parse:

```typescript
const body = await response.json() as {
  detail?: string | { message?: string; violations?: ShaclViolation[] };
};
if (typeof body.detail === "object" && body.detail) {
  detail = body.detail.message ?? detail;
  violations = body.detail.violations;
}
```

- [ ] **Step 2: `ontologyService.validateStream`**

```typescript
validateStream(engagementId: string, streamType: ValueStreamType): Promise<{
  valid: boolean;
  violations: ShaclViolation[];
}> {
  return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}/validate`, {
    method: "POST",
  });
}
```

- [ ] **Step 3: `ShaclViolationsPanel`**

Presentational list: focus, path, message. Empty → null. Title “Violations”.

- [ ] **Step 4: Wire ontology workspace**

- State `violations: ShaclViolation[]`
- `handleSaveClass` catch: if `OntologyApiError` with `violations`, set panel; keep error toast short
- Button **Validate stream** → `validateStream` → set panel; status “N issues” / “Stream valid”
- Clear violations on successful save

- [ ] **Step 5: Typecheck touched files**

Run: `cd apps/web && ./node_modules/.bin/tsc --noEmit -p tsconfig.json 2>&1 | rg "ontology|backend|shacl" || true`  
Expected: no new errors in touched ontology/backend files (ignore pre-existing unrelated tsc debt).

- [ ] **Step 6: Commit**

```bash
git add apps/web/lib/api/backend.ts apps/web/lib/api/ontology-service.ts \
  apps/web/components/ontology/shacl-violations-panel.tsx \
  apps/web/components/ontology/ontology-workspace.tsx
git commit -m "feat(web): ontology SHACL violations panel and Validate stream"
```

---

### Task 4: Docs + archive PB-030

**Files:**
- Modify: `docs/SPECS.md` — ingest SHACL + class-field runtime gate; note Fuseki-native still later
- Modify: `docs/UserManual.md` — Validate stream; what blocks class save
- Modify: `docs/PRODUCT_BACKLOG.md` — remove PB-030
- Modify: `docs/PRODUCT_ARCHIVE.md` — add PB-030 evidence
- Modify: `docs/superpowers/specs/2026-08-17-shacl-validate-design.md` — Status: Implemented; check Done when

- [ ] **Step 1: Docs edits** as above  
- [ ] **Step 2: Commit**

```bash
git add docs/ README.md 2>/dev/null; git add docs/
git commit -m "docs: archive PB-030 SHACL ingest + class runtime gate"
```

---

## Spec coverage check

| Spec requirement | Task |
|------------------|------|
| `shapes.ttl` + pyshacl ingest beside Python | 1 |
| Fix `OTS` namespace | 1 |
| Hard gate class PATCH | 2 |
| Soft links / Validate stream API | 2 |
| Violation UI + Validate stream button | 3 |
| SPECS / UserManual / archive PB-030 | 4 |
| Not Fuseki-native / not BPMN SHACL | Out of scope (no task) |

## Placeholder scan

No TBD steps; shapes enum list must be concrete `sh:in` values matching `FUNCTION_UNIT_IDS`.

---

## Execution

Prefer sequential tasks in one session (inline) or subagent-per-task. Commit when user asks unless execution mode says otherwise.
