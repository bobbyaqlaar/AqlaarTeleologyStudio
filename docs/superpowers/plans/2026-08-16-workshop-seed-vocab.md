# Workshop Seed Vocabulary Implementation Plan

> **Status:** Implemented 2026-08-16  
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship curated Schema.org + Dublin Core SKOS thesauri and consultant Promote/Demote into a per-engagement Fuseki seeds graph (`urn:ots:engagement:{id}:seeds`), with map-first hybrid binding.

**Architecture:** Seed TTL files drop into `data/thesaurus/` and load via existing `ensure_thesaurus_loaded`. Stream graphs keep `ots:mapsToConcept`; Promote inserts `owl:Class` stubs into the engagement seeds graph and `owl:equivalentClass` on the stream class. Web reuses `ThesaurusPanel` + shared thesauri constants; no live vocabulary HTTP.

**Tech Stack:** FastAPI, Fuseki SPARQL, existing `fuseki_client` / `ontology_router` / `scope.ConsultantDep`, Next.js ontology UI, Playwright e2e.

**Spec:** `docs/superpowers/specs/2026-08-16-workshop-seed-vocab-design.md`

## Global Constraints

- DRY: reuse `fuseki_client` (`_put_ttl`, `search_thesaurus`, `set_concept_mapping`, `fetch_graph`, `fetch_class`, `_classes_from_bindings`), `validate_stream`, `ConsultantDep` / `_require_class_scope`, `apiFetch` / `ontologyService`, existing ThesaurusPanel chrome.
- No new vocabulary HTTP client; no new UI kit files; no duplicate framework lists (one `lib/constants/thesauri.ts`).
- Promote/demote: consultant-only API; UI gated on `canEditAll`.
- Map first, then Promote (v1).
- No Gate 2 reasoner, FIBO/GR/Wikidata, Ask wiring.
- Seed TTL refresh later = extend **industry-standards agent** only (not a new agent).
- Before any new function: search shared libs; prefer extend over create.

---

## File map

| File | Responsibility |
|------|----------------|
| `data/thesaurus/schema.ttl` | SKOS Schema.org core concepts + exactMatch |
| `data/thesaurus/dc.ttl` | SKOS Dublin Core concepts + exactMatch |
| `services/api/fuseki_client.py` | `seeds_graph_uri`, exactMatch resolve, promote/demote, equivalentSeeds in class fetch |
| `services/api/models.py` | `equivalentSeeds`, `seedClasses` on responses |
| `services/api/ontology_router.py` | promote/demote routes; GET graph includes seeds |
| `services/api/tests/test_seed_vocab.py` | URI helper + promote idempotency / reload survival (Fuseki or skip) |
| `apps/web/lib/constants/thesauri.ts` | Single framework catalog for UI |
| `apps/web/lib/types/index.ts` | `OwlClass.equivalentSeeds`, `OntologyGraph.seedClasses`, framework union |
| `apps/web/lib/api/ontology-service.ts` | `promoteSeed` / `demoteSeed` |
| `apps/web/components/ontology/thesaurus-panel.tsx` | Promote/Demote controls |
| `apps/web/components/process-model/concept-picker.tsx` | Import shared thesauri constant |
| `apps/web/e2e/seed-promote.spec.ts` | Map → Promote → reload survival |
| `docs/SPECS.md`, `docs/UserManual.md`, `docs/PRODUCT_BACKLOG.md` | Docs + backlog note |

---

### Task 1: Seed thesaurus TTL files

**Files:**
- Create: `data/thesaurus/schema.ttl`
- Create: `data/thesaurus/dc.ttl`
- Test: shell check that `list_thesauri` stems include `schema` and `dc`

**Interfaces:**
- Consumes: existing `THESAURUS_DIR` / `list_thesauri()` glob `*.ttl`
- Produces: frameworks `schema`, `dc` discoverable; concepts with `skos:exactMatch` to canonical IRIs

- [ ] **Step 1: Write `data/thesaurus/schema.ttl`**

```turtle
@prefix schema: <https://schema.org/> .
@prefix skos:   <http://www.w3.org/2004/02/skos/core#> .
@prefix thes:   <http://ots.local/thesaurus/> .

thes:schema a skos:ConceptScheme ;
    skos:prefLabel "Schema.org core"@en .

<http://ots.local/thesaurus/schema/Organization> a skos:Concept ;
    skos:inScheme thes:schema ;
    skos:prefLabel "Organization"@en ;
    skos:exactMatch schema:Organization .

<http://ots.local/thesaurus/schema/Person> a skos:Concept ;
    skos:inScheme thes:schema ;
    skos:prefLabel "Person"@en ;
    skos:exactMatch schema:Person .

<http://ots.local/thesaurus/schema/Product> a skos:Concept ;
    skos:inScheme thes:schema ;
    skos:prefLabel "Product"@en ;
    skos:exactMatch schema:Product .

<http://ots.local/thesaurus/schema/SoftwareApplication> a skos:Concept ;
    skos:inScheme thes:schema ;
    skos:prefLabel "Software Application"@en ;
    skos:exactMatch schema:SoftwareApplication .

<http://ots.local/thesaurus/schema/Order> a skos:Concept ;
    skos:inScheme thes:schema ;
    skos:prefLabel "Order"@en ;
    skos:exactMatch schema:Order .
```

- [ ] **Step 2: Write `data/thesaurus/dc.ttl`**

```turtle
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix skos:    <http://www.w3.org/2004/02/skos/core#> .
@prefix thes:    <http://ots.local/thesaurus/> .

thes:dc a skos:ConceptScheme ;
    skos:prefLabel "Dublin Core terms"@en .

<http://ots.local/thesaurus/dc/Agent> a skos:Concept ;
    skos:inScheme thes:dc ;
    skos:prefLabel "Agent"@en ;
    skos:exactMatch dcterms:Agent .

<http://ots.local/thesaurus/dc/BibliographicResource> a skos:Concept ;
    skos:inScheme thes:dc ;
    skos:prefLabel "Document"@en ;
    skos:exactMatch dcterms:BibliographicResource .

<http://ots.local/thesaurus/dc/creator> a skos:Concept ;
    skos:inScheme thes:dc ;
    skos:prefLabel "Creator"@en ;
    skos:exactMatch dcterms:creator .

<http://ots.local/thesaurus/dc/subject> a skos:Concept ;
    skos:inScheme thes:dc ;
    skos:prefLabel "Subject"@en ;
    skos:exactMatch dcterms:subject .

<http://ots.local/thesaurus/dc/created> a skos:Concept ;
    skos:inScheme thes:dc ;
    skos:prefLabel "Date Created"@en ;
    skos:exactMatch dcterms:created .
```

- [ ] **Step 3: Verify discovery**

Run from repo root:

```bash
cd services/api && python -c "from fuseki_client import FusekiClient; t=FusekiClient.list_thesauri(); assert 'schema' in t and 'dc' in t, t; print('ok', sorted(t))"
```

Expected: `ok` line including `schema` and `dc` (use project venv that has deps if import pulls fastapi — or run via the API venv/`uv run` used for uvicorn).

- [ ] **Step 4: Commit**

```bash
git add data/thesaurus/schema.ttl data/thesaurus/dc.ttl
git commit -m "data: add Schema.org and Dublin Core SKOS seed thesauri"
```

---

### Task 2: Model + `seeds_graph_uri` + class fetch `equivalentSeeds`

**Files:**
- Modify: `services/api/models.py` (`OwlClassModel`, `OntologyGraphResponse`)
- Modify: `services/api/fuseki_client.py` (`seeds_graph_uri`, SPARQL SELECT + `_classes_from_bindings`)
- Test: `services/api/tests/test_seed_vocab.py`

**Interfaces:**
- Consumes: existing `_classes_from_bindings`, `fetch_graph`, `fetch_class`
- Produces:
  - `FusekiClient.seeds_graph_uri(engagement_id: str) -> str`
  - `OwlClassModel.equivalent_seeds: list[str]` alias `equivalentSeeds`
  - `OntologyGraphResponse.seed_classes: list[OwlClassModel]` alias `seedClasses`
  - Class dict key `"equivalentSeeds": list[str]`

- [ ] **Step 1: Write failing unit test for URI helper**

Create `services/api/tests/test_seed_vocab.py`:

```python
from __future__ import annotations

from fuseki_client import FusekiClient


def test_seeds_graph_uri() -> None:
    assert (
        FusekiClient.seeds_graph_uri("eng-abc")
        == "urn:ots:engagement:eng-abc:seeds"
    )


def test_stream_graph_uri_unchanged() -> None:
    client = FusekiClient()
    assert client.graph_uri("eng-abc", "o2c") == "urn:ots:engagement:eng-abc:stream:o2c"
```

- [ ] **Step 2: Run test — expect fail**

```bash
cd services/api && python -m pytest tests/test_seed_vocab.py::test_seeds_graph_uri -v
```

Expected: FAIL (`seeds_graph_uri` missing) or pytest not installed → `uv run --with pytest python -m pytest …` / install pytest in API env first.

- [ ] **Step 3: Add `seeds_graph_uri` next to `graph_uri`**

In `fuseki_client.py`:

```python
def graph_uri(self, engagement_id: str, stream_type: str) -> str:
    return f"urn:ots:engagement:{engagement_id}:stream:{stream_type}"

@staticmethod
def seeds_graph_uri(engagement_id: str) -> str:
    return f"urn:ots:engagement:{engagement_id}:seeds"
```

- [ ] **Step 4: Extend SPARQL + bindings for `equivalentSeeds`**

In `fetch_graph` / `fetch_class` SELECT clauses, add:

```sparql
OPTIONAL { ?class owl:equivalentClass ?equiv }
```

(ensure `PREFIX owl:` already present).

In `_classes_from_bindings`, initialize `"equivalentSeeds": []` and append distinct `binding.get("equiv", {}).get("value")` values (only IRIs).

- [ ] **Step 5: Extend Pydantic models**

In `models.py` on `OwlClassModel`:

```python
equivalent_seeds: list[str] = Field(default_factory=list, alias="equivalentSeeds")
```

On `OntologyGraphResponse`:

```python
seed_classes: list[OwlClassModel] = Field(default_factory=list, alias="seedClasses")
```

- [ ] **Step 6: Re-run unit tests — expect pass**

```bash
cd services/api && python -m pytest tests/test_seed_vocab.py -v
```

Expected: PASS for URI tests.

- [ ] **Step 7: Commit**

```bash
git add services/api/fuseki_client.py services/api/models.py services/api/tests/test_seed_vocab.py
git commit -m "feat(api): seeds graph URI and equivalentSeeds on OWL classes"
```

---

### Task 3: Promote / demote in Fuseki + ontology routes

**Files:**
- Modify: `services/api/fuseki_client.py` (resolve exactMatch, promote, demote)
- Modify: `services/api/ontology_router.py` (routes + GET `seedClasses`)
- Modify: `services/api/tests/test_seed_vocab.py` (integration tests; skip if Fuseki down)

**Interfaces:**
- Consumes: `seeds_graph_uri`, `set_concept_mapping`, `ConsultantDep`, `ConceptMappingRequest`, `_require_class_scope`, `_class_or_404`
- Produces:
  - `async def resolve_concept_exact_match(self, concept_uri: str) -> tuple[str, str]` → `(seed_iri, label)`
  - `async def promote_seed(self, engagement_id, stream_type, class_uri, concept_uri) -> None`
  - `async def demote_seed(self, engagement_id, stream_type, class_uri, concept_uri) -> None`
  - Routes: `POST .../seeds/promote`, `POST .../seeds/demote`

- [ ] **Step 1: Add failing integration test stubs**

Append to `tests/test_seed_vocab.py`:

```python
import os
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("OTS_SEED_IT") != "1",
    reason="Set OTS_SEED_IT=1 with Fuseki up for integration tests",
)


@pytest.mark.asyncio
async def test_promote_idempotent_and_survives_reload() -> None:
    from fuseki_client import FusekiClient

    fuseki = FusekiClient()
    eng = "eng-seed-test"
    stream = "o2c"
    stream_uri = fuseki.graph_uri(eng, stream)
    seeds_uri = FusekiClient.seeds_graph_uri(eng)
    await fuseki.ensure_dataset()
    await fuseki.clear_graph(stream_uri)
    await fuseki.clear_graph(seeds_uri)
    await fuseki.load_baseline(stream_uri, stream, "generic")
    classes = await fuseki.fetch_graph(stream_uri)
    assert classes, "baseline must load classes"
    class_uri = classes[0]["uri"]
    concept = "http://ots.local/thesaurus/schema/Order"
    await fuseki.ensure_thesaurus_loaded("schema")
    await fuseki.set_concept_mapping(stream_uri, class_uri, concept)
    await fuseki.promote_seed(eng, stream, class_uri, concept)
    await fuseki.promote_seed(eng, stream, class_uri, concept)  # idempotent
    after = await fuseki.fetch_class(stream_uri, class_uri)
    assert "https://schema.org/Order" in after["equivalentSeeds"]
    seeds = await fuseki.fetch_graph(seeds_uri)
    assert any(c["uri"] == "https://schema.org/Order" for c in seeds)
    await fuseki.reload_baseline(stream_uri, stream, "generic")
    # remapped equivalentClass must be re-applied by promote persistence?
```

**Important v1 persistence rule (from Approach 3):** reload clears **stream** graph, which also clears `owl:equivalentClass` and `mapsToConcept` on stream classes. Seeds stubs remain. Spec success criterion requires equivalentSeeds after reload — therefore promote must either:

1. **Re-link after reload** from seeds graph (auto: on `get_graph` / initialize, for each seed stub, restore links — too magic), or  
2. **Persist promotions in Postgres** and re-apply after reload, or  
3. **Accept** that reload wipes stream links but stubs remain; consultant re-maps + re-promotes.

Spec §4.3 says: *“Reload baseline: clear_graph + load on stream URI only. Seeds graph untouched.”* and success criteria say equivalentSeeds survive reload. **Resolve in this task as:** after `reload_baseline`, call new `reapply_seed_equivalences(engagement_id, stream_type)` that, for each stub in seeds graph, if the stream still has a class with `ots:mapsToConcept` pointing at a concept whose exactMatch is that stub, re-INSERT `equivalentClass`.  

**Simpler v1 that still meets spirit:** store promotion rows is out of scope; instead **on `get_graph` after fetch**, for each stream class, if any `mappedConcepts` exactMatch IRI exists as a class in the seeds graph, treat that IRI as `equivalentSeeds` even without a live `owl:equivalentClass` triple (derived join). Promote still writes both stub + equivalentClass for reasoner-ready graphs; GET enriches via join so reload + re-map restores display when map is re-done…  

**Locked implementation for this plan (meets “seeds untouched” + useful UX):**

1. Promote writes stub + `equivalentClass` as designed.  
2. `fetch_class` / graph enrichment: `equivalentSeeds` = union of (a) `owl:equivalentClass` IRIs and (b) exactMatch IRIs of mapped concepts that exist as classes in the seeds graph.  
3. After reload, maps are gone until user remaps; if they remap the same concept and stub still exists, GET shows equivalentSeeds via (b) **without** requiring Promote again. Optional: Promote button hidden when (b) already true; Demote deletes stub + any equivalentClass.

Update the integration test accordingly: after reload, re-`set_concept_mapping` then `fetch_class` — expect Order in `equivalentSeeds` via seeds join **without** second promote.

- [ ] **Step 2: Implement `resolve_concept_exact_match`**

```python
async def resolve_concept_exact_match(self, concept_uri: str) -> tuple[str, str]:
    """Return (seed_iri, label). Searches all loaded thesaurus graphs for concept."""
    # Query across thesaurus graphs listed by list_thesauri(); ensure_thesaurus_loaded each.
    # SELECT ?match ?label WHERE {
    #   GRAPH ?g {
    #     <concept> skos:prefLabel ?label .
    #     OPTIONAL { <concept> skos:exactMatch ?match }
    #   }
    # }
    # seed_iri = match or concept_uri; label = prefLabel or local name
```

Raise `FusekiError(..., 404)` if concept not found.

- [ ] **Step 3: Implement `promote_seed` / `demote_seed`**

```python
async def promote_seed(
    self,
    engagement_id: str,
    stream_type: str,
    class_uri: str,
    concept_uri: str,
) -> None:
    stream_uri = self.graph_uri(engagement_id, stream_type)
    seeds_uri = self.seeds_graph_uri(engagement_id)
    seed_iri, label = await self.resolve_concept_exact_match(concept_uri)
    # Verify mapsToConcept exists (query ASK); else FusekiError 400
    await self.update(f"""
      PREFIX owl: <http://www.w3.org/2002/07/owl#>
      PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
      INSERT DATA {{
        GRAPH <{seeds_uri}> {{
          <{seed_iri}> a owl:Class ;
            rdfs:label "{self._escape(label)}"@en .
        }}
      }}
    """)
    await self.update(f"""
      PREFIX owl: <http://www.w3.org/2002/07/owl#>
      INSERT DATA {{
        GRAPH <{stream_uri}> {{
          {self._iri(class_uri)} owl:equivalentClass <{seed_iri}> .
        }}
      }}
    """)

async def demote_seed(...) -> None:
    # DELETE equivalentClass from stream class for seed_iri
    # ASK if any remaining equivalentClass to seed_iri in any stream of engagement
    #   (query GRAPH ?g with URI prefix urn:ots:engagement:{id}:stream:)
    # If none: DELETE stub from seeds graph
```

- [ ] **Step 4: Enrich `equivalentSeeds` with seeds-graph join**

After building class dict in `fetch_class` / when assembling GET graph classes, for each class with `mappedConcepts`, resolve exactMatch (cache per request) and if that IRI appears in `fetch_graph(seeds_uri)` class URIs, ensure it is in `equivalentSeeds`.

- [ ] **Step 5: Wire router**

```python
from scope import ConsultantDep, require_edit_element  # ConsultantDep for promote

@router.post("/{engagement_id}/{stream_type}/seeds/promote", response_model=OwlClassModel)
async def promote_seed(
    engagement_id: str,
    stream_type: str,
    payload: ConceptMappingRequest,
    actor: Actor = ConsultantDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)
    await _require_class_scope(actor, graph_uri, payload.class_uri)
    await fuseki.promote_seed(
        engagement_id, stream_type, payload.class_uri, payload.concept_uri
    )
    return await _class_or_404(graph_uri, payload.class_uri)

# demote similarly

# In get_graph:
payload = await _load_ontology_payload(...)
seeds = []
try:
    seeds = await fuseki.fetch_graph(fuseki.seeds_graph_uri(engagement_id))
except FusekiError:
    seeds = []
# enrich classes' equivalentSeeds via join helper
return OntologyGraphResponse(
    graphUri=graph_uri,
    classes=[...],
    edges=[...],
    seedClasses=[OwlClassModel(**c) for c in seeds],
)
```

Note: `_class_or_404` must pass engagement_id for join enrichment — either change signature to `(engagement_id, stream_type, class_uri)` or enrich inside `fetch_class` when seeds_uri known. Prefer extending `fetch_class(graph_uri, class_uri, *, seeds_graph_uri: str | None = None)`.

- [ ] **Step 6: Run unit + optional IT**

```bash
cd services/api && python -m pytest tests/test_seed_vocab.py -v
OTS_SEED_IT=1 python -m pytest tests/test_seed_vocab.py -v
```

Expected: unit PASS; IT PASS with Fuseki + baselines.

- [ ] **Step 7: Commit**

```bash
git add services/api/fuseki_client.py services/api/ontology_router.py services/api/tests/test_seed_vocab.py
git commit -m "feat(api): promote and demote engagement seed types"
```

---

### Task 4: Web types, shared thesauri constant, ontologyService

**Files:**
- Create: `apps/web/lib/constants/thesauri.ts`
- Modify: `apps/web/lib/types/index.ts`
- Modify: `apps/web/lib/api/ontology-service.ts`
- Modify: `apps/web/components/ontology/thesaurus-panel.tsx` (import only in this task if promoting UI is Task 5 — here swap FRAMEWORKS import)
- Modify: `apps/web/components/process-model/concept-picker.tsx`

**Interfaces:**
- Consumes: API aliases `equivalentSeeds`, `seedClasses`
- Produces:
  - `THESAURUS_FRAMEWORKS: { id: ThesaurusFramework; label: string }[]`
  - `ontologyService.promoteSeed(...)` / `demoteSeed(...)`
  - `OwlClass.equivalentSeeds: string[]`
  - `OntologyGraph.seedClasses?: OwlClass[]`

- [ ] **Step 1: Create `apps/web/lib/constants/thesauri.ts`**

```typescript
import type { ThesaurusFramework } from "@/lib/types";

export const THESAURUS_FRAMEWORKS: Array<{
  id: ThesaurusFramework;
  label: string;
}> = [
  { id: "apqc", label: "APQC PCF" },
  { id: "etom", label: "TM Forum eTOM" },
  { id: "sid", label: "TM Forum SID" },
  { id: "schema", label: "Schema.org" },
  { id: "dc", label: "Dublin Core" },
];
```

- [ ] **Step 2: Update types**

```typescript
export interface OwlClass {
  uri: string;
  label: string;
  functionUnit?: FunctionalUnit;
  linkedBpmnElements: string[];
  mappedConcepts: string[];
  supportsGoals: string[];
  equivalentSeeds?: string[];
}

export type ThesaurusFramework =
  | "apqc"
  | "etom"
  | "sid"
  | "schema"
  | "dc";

export interface OntologyGraph {
  graphUri: string;
  classes: OwlClass[];
  edges: OntologyEdge[];
  seedClasses?: OwlClass[];
}
```

- [ ] **Step 3: Add service methods** (mirror `mapConcept`)

```typescript
async promoteSeed(
  engagementId: string,
  streamType: ValueStreamType,
  classUri: string,
  conceptUri: string,
): Promise<OwlClass> {
  return apiFetch(
    `/api/v1/ontology/${engagementId}/${streamType}/seeds/promote`,
    { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
  );
},

async demoteSeed(
  engagementId: string,
  streamType: ValueStreamType,
  classUri: string,
  conceptUri: string,
): Promise<OwlClass> {
  return apiFetch(
    `/api/v1/ontology/${engagementId}/${streamType}/seeds/demote`,
    { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
  );
},
```

- [ ] **Step 4: Replace local FRAMEWORKS** in `thesaurus-panel.tsx` and `concept-picker.tsx` with `THESAURUS_FRAMEWORKS` import. Delete local arrays.

- [ ] **Step 5: Typecheck**

```bash
cd apps/web && npx tsc --noEmit
```

Expected: no errors on touched files.

- [ ] **Step 6: Commit**

```bash
git add apps/web/lib/constants/thesauri.ts apps/web/lib/types/index.ts apps/web/lib/api/ontology-service.ts apps/web/components/ontology/thesaurus-panel.tsx apps/web/components/process-model/concept-picker.tsx
git commit -m "feat(web): Schema.org/DC frameworks and seed promote API client"
```

---

### Task 5: ThesaurusPanel Promote / Demote UI

**Files:**
- Modify: `apps/web/components/ontology/thesaurus-panel.tsx`
- Modify: `apps/web/components/ontology/ontology-workspace.tsx` (handlers + pass `canPromote`)

**Interfaces:**
- Consumes: `promoteSeed` / `demoteSeed`, `OwlClass.equivalentSeeds`, `canEditAll`
- Produces: UI actions calling parent handlers

- [ ] **Step 1: Extend `ThesaurusPanelProps`**

```typescript
interface ThesaurusPanelProps {
  selectedClass: OwlClass | null;
  canEdit: boolean;
  canPromote: boolean; // consultant / canEditAll
  promoting: boolean;
  onMap: (conceptUri: string) => void;
  onUnmap: (conceptUri: string) => void;
  onPromote: (conceptUri: string) => void;
  onDemote: (conceptUri: string) => void;
  mapping: boolean;
}
```

- [ ] **Step 2: Per mapped concept chip**

For each `selectedClass.mappedConcepts` entry, if `framework` is `schema` or `dc` (or concept URI contains `/thesaurus/schema/` or `/thesaurus/dc/`):

- If seed IRI (from concept — show Promote if not in `equivalentSeeds`): button **Promote to engagement seeds**
- If already in `equivalentSeeds`: button **Demote**

Use existing `Button` / `Badge` — no new components.

- [ ] **Step 3: Wire handlers in `ontology-workspace.tsx`**

```typescript
const handlePromoteSeed = async (conceptUri: string): Promise<void> => {
  if (!selectedClass || !canEditAll) return;
  setLinking(true);
  try {
    const updated = await ontologyService.promoteSeed(
      engagementId, streamType, selectedClass.uri, conceptUri,
    );
    applyClassUpdate(updated);
    setStatusMessage(`Promoted seed for ${updated.label}.`);
  } catch (err) {
    setError(err instanceof OntologyApiError ? err.message : "Promote failed.");
  } finally {
    setLinking(false);
  }
};
// demote similarly
```

Pass `canPromote={canEditAll}` into `ThesaurusPanel`.

- [ ] **Step 4: Manual smoke** (dev stack): Ontology → framework Schema.org → search Order → Map → Promote → status message; Demote.

- [ ] **Step 5: Commit**

```bash
git add apps/web/components/ontology/thesaurus-panel.tsx apps/web/components/ontology/ontology-workspace.tsx
git commit -m "feat(web): Promote and Demote engagement seeds in thesaurus panel"
```

---

### Task 6: E2E + docs + backlog note

**Files:**
- Create: `apps/web/e2e/seed-promote.spec.ts`
- Modify: `docs/SPECS.md` (thesaurus + seeds graph)
- Modify: `docs/UserManual.md` (Map then Promote)
- Modify: `docs/PRODUCT_BACKLOG.md` (industry-standards agent refresh schema/dc)

- [ ] **Step 1: Write Playwright spec**

```typescript
import { expect, test } from "@playwright/test";
import { pickOption } from "./lib/demo-recording-flow";

test("schema map then promote survives stream remount", async ({ page }) => {
  const name = `Seed E2E ${Date.now()}`;
  await page.goto("/engagements");
  await page.getByRole("button", { name: "New engagement" }).click();
  await page.locator("#engagement-name").fill(name);
  await page.locator("#engagement-client").fill("Seed Client");
  await page.locator("#engagement-industry").click();
  await pickOption(page, "Generic (APQC cross-industry)");
  await page.getByRole("button", { name: "Create and open streams" }).click();
  await expect(page).toHaveURL(/\/streams$/);
  const engagementId = page.url().match(/\/engagements\/(eng-[a-f0-9]+)\//)?.[1];
  expect(engagementId).toBeTruthy();

  const o2c = page.locator('[data-slot="card"]').filter({ hasText: "O2C" });
  await o2c.getByRole("button", { name: "Load baseline" }).click();
  await expect(o2c.getByText("Loaded", { exact: true })).toBeVisible();

  await page.goto(`/engagements/${engagementId}/streams/o2c/ontology`);
  // Select first class in tree/list (use existing selectors from consultant-flow)
  // Switch thesaurus to Schema.org, search Order, Map, Promote
  await expect(page.getByRole("button", { name: /Promote to engagement seeds/i })).toBeVisible({
    timeout: 30_000,
  });
  await page.getByRole("button", { name: /Promote to engagement seeds/i }).click();
  await expect(page.getByText(/Promoted seed/i)).toBeVisible();

  await page.reload();
  // Remap if needed; assert Promoted/Demote or equivalent seed chip still meaningful
  await expect(page.getByRole("button", { name: /Demote/i })).toBeVisible({
    timeout: 30_000,
  });
});
```

Align selectors with real ontology workspace DOM while implementing (read `consultant-flow.spec.ts`).

- [ ] **Step 2: Run e2e**

```bash
cd apps/web && npm run test:e2e -- e2e/seed-promote.spec.ts
```

Expected: PASS with API + web + Fuseki up.

- [ ] **Step 3: Docs**

SPECS — under ontology/thesaurus: frameworks include `schema`/`dc`; graph `urn:ots:engagement:{id}:seeds`; Promote consultant-only.

UserManual — Ontology section: Map Schema.org/DC concept, then **Promote to engagement seeds**; Demote removes stub when unused.

PRODUCT_BACKLOG — under P1 or PB-014 notes:

```markdown
| PB-014 | … | Open | Also: refresh `data/thesaurus/schema.ttl` + `dc.ttl` from published dumps (same industry-standards agent — not a separate agent) |
```

Or add a bullet under suggested next slice / PB-014 row Notes column only — do not create a new agent PB.

- [ ] **Step 4: Commit**

```bash
git add apps/web/e2e/seed-promote.spec.ts docs/SPECS.md docs/UserManual.md docs/PRODUCT_BACKLOG.md
git commit -m "test+docs: seed promote e2e and vocabulary documentation"
```

- [ ] **Step 5: Mark plan/spec status**

Set plan header status Implemented when all tasks done; set spec Status to Implemented.

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| schema.ttl / dc.ttl curated | Task 1 |
| list_thesauri discovery | Task 1 |
| seeds graph URI Approach 3 | Task 2 |
| equivalentSeeds + seedClasses | Task 2–3 |
| Map then Promote / Demote API | Task 3 |
| ConsultantDep | Task 3 |
| Reload leaves seeds; join enrichment | Task 3 |
| Shared thesauri constant | Task 4 |
| ThesaurusPanel Promote UI | Task 5 |
| E2E | Task 6 |
| SPECS / UserManual / industry-standards backlog merge | Task 6 |
| No live HTTP / no Gate 2 / no Ask | Global Constraints |

## Placeholder / consistency self-review

- No TBD steps; persistence-after-reload resolved via seeds-graph join on GET (documented in Task 3).
- Names consistent: `promote_seed` / `promoteSeed`, `seeds_graph_uri`, `equivalentSeeds`, `seedClasses`.
- `ConceptMappingRequest` reused for promote/demote bodies.
