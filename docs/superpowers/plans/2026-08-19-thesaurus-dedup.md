# Thesaurus Dedup (eTOM/SID) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse same-`prefLabel` + same-`broader` duplicate SKOS concepts in eTOM/SID thesauri (Phase A post-pass), then prevent reintroduction on emit (Phase B).

**Architecture:** Pure rdflib helper `dedupe_thesaurus_graph` groups concepts by normalized prefLabel + broader (or TOP), picks a deterministic survivor, remaps child/related refs, drops losers. CLI `ots-ingest thesaurus-dedup` runs it on `data/thesaurus/{etom,sid}.ttl` and writes a markdown report. `skos.emit` skips duplicate `(name, parent_id)` for etom/sid only.

**Tech Stack:** Python, rdflib, typer (`ots-ingest`), pytest.

**Spec:** `docs/superpowers/specs/2026-08-19-thesaurus-dedup-design.md`

## Global Constraints

- Merge key: same `skos:prefLabel` (casefold strip) **and** same `skos:broader` (or both top-level / no broader).
- **Never** merge same label across different parents.
- Frameworks this slice: **etom** + **sid** only. APQC / schema / dc unchanged.
- Survivor order: non-empty definition → URI/notation without noise tokens (`diagram`, `$diagram`, `zTemplate`, `unused`, case-insensitive) → lexicographically smallest URI.
- Remap `skos:broader` / `skos:narrower` / `skos:related` / `skos:hasTopConcept` object refs from loser → survivor; delete loser subject triples.
- No LLM / no human YAML gate / no Fuseki SPARQL live delete (TTL is source of truth).
- Report path: `services/ingest/mapping/thesaurus-dedup-report.md`.

---

## File map

| File | Role |
|------|------|
| `services/ingest/thesaurus_dedup.py` | Core dedupe algorithm + report helpers |
| `services/ingest/tests/test_thesaurus_dedup.py` | Unit tests (tiny graphs) |
| `services/ingest/cli.py` | `thesaurus-dedup` command |
| `services/ingest/emitters/skos.py` | Phase B: skip same name+parent for etom/sid |
| `services/ingest/tests/test_skos_emit_dedupe.py` | Emit-time skip tests |
| `data/thesaurus/etom.ttl` / `sid.ttl` | Phase A apply output |
| `services/ingest/mapping/thesaurus-dedup-report.md` | Generated report |
| `docs/OPERATIONS.md` | Fuseki thesaurus refresh after TTL change |
| `docs/SPECS.md` / `docs/UserManual.md` | Brief CLI note |
| `docs/PRODUCT_BACKLOG.md` → `PRODUCT_ARCHIVE.md` | Archive PB-032 |

---

### Task 1: Core dedupe library + unit tests

**Files:**
- Create: `services/ingest/thesaurus_dedup.py`
- Create: `services/ingest/tests/test_thesaurus_dedup.py`

**Interfaces:**
- Produces:
  - `NOISE_TOKENS: tuple[str, ...] = ("diagram", "$diagram", "ztemplate", "unused")` (match casefold)
  - `@dataclass DedupStats: before_concepts: int; after_concepts: int; dropped: int; samples: list[tuple[str, str, str]]`  # (loser_uri, survivor_uri, prefLabel)
  - `norm_label(label: str) -> str` → `label.strip().casefold()`
  - `pick_survivor(graph: Graph, candidates: list[URIRef]) -> URIRef`
  - `dedupe_thesaurus_graph(graph: Graph) -> tuple[Graph, DedupStats]` — returns **new** graph (or mutated copy); caller owns serialize
  - `format_dedup_report(framework: str, stats: DedupStats) -> str` — markdown section

- [ ] **Step 1: Write failing tests**

```python
# services/ingest/tests/test_thesaurus_dedup.py
from rdflib import RDF, SKOS, Graph, Literal, Namespace, URIRef

from services.ingest.thesaurus_dedup import dedupe_thesaurus_graph, pick_survivor

THES = Namespace("http://ots.local/thesaurus/")


def _concept(
    g: Graph,
    uri: URIRef,
    label: str,
    *,
    broader: URIRef | None = None,
    definition: str | None = None,
    notation: str | None = None,
) -> None:
    g.add((uri, RDF.type, SKOS.Concept))
    g.add((uri, SKOS.prefLabel, Literal(label, lang="en")))
    if broader is not None:
        g.add((uri, SKOS.broader, broader))
    if definition is not None:
        g.add((uri, SKOS.definition, Literal(definition, lang="en")))
    if notation is not None:
        g.add((uri, SKOS.notation, Literal(notation)))


def test_same_label_same_broader_collapses_to_one():
    g = Graph()
    parent = THES["etom/P"]
    a = THES["etom/A"]
    b = THES["etom/B"]
    _concept(g, parent, "Parent")
    _concept(g, a, "Dup", broader=parent, definition="keep me")
    _concept(g, b, "Dup", broader=parent)
    out, stats = dedupe_thesaurus_graph(g)
    concepts = list(out.subjects(RDF.type, SKOS.Concept))
    assert len([c for c in concepts if c in (a, b)]) == 1
    assert a in out  # definition wins
    assert b not in list(out.subjects())
    assert stats.dropped == 1


def test_same_label_different_broader_kept():
    g = Graph()
    p1, p2 = THES["etom/P1"], THES["etom/P2"]
    a, b = THES["etom/A"], THES["etom/B"]
    _concept(g, p1, "P1")
    _concept(g, p2, "P2")
    _concept(g, a, "Final", broader=p1)
    _concept(g, b, "Final", broader=p2)
    out, stats = dedupe_thesaurus_graph(g)
    assert a in out and b in out
    assert stats.dropped == 0


def test_child_broader_rewritten_to_survivor():
    g = Graph()
    parent = THES["etom/P"]
    keep, drop, child = THES["etom/Keep"], THES["etom/Drop"], THES["etom/Child"]
    _concept(g, parent, "Parent")
    _concept(g, keep, "Dup", broader=parent, definition="yes")
    _concept(g, drop, "Dup", broader=parent)
    _concept(g, child, "Kid", broader=drop)
    out, _ = dedupe_thesaurus_graph(g)
    assert (child, SKOS.broader, keep) in out
    assert (child, SKOS.broader, drop) not in out


def test_noise_uri_loses_to_clean():
    g = Graph()
    parent = THES["sid/P"]
    clean = THES["sid/Clean"]
    noisy = THES["sid/Foo$diagram"]
    _concept(g, parent, "Parent")
    _concept(g, clean, "X", broader=parent, notation="Clean")
    _concept(g, noisy, "X", broader=parent, notation="Foo$diagram")
    assert pick_survivor(g, [noisy, clean]) == clean
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS && uv run pytest services/ingest/tests/test_thesaurus_dedup.py -v`  
Expected: import failure for `thesaurus_dedup`

- [ ] **Step 3: Implement `thesaurus_dedup.py`**

```python
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from rdflib import RDF, SKOS, Graph, URIRef

NOISE_TOKENS = ("diagram", "$diagram", "ztemplate", "unused")


@dataclass
class DedupStats:
    before_concepts: int
    after_concepts: int
    dropped: int
    samples: list[tuple[str, str, str]] = field(default_factory=list)


def norm_label(label: str) -> str:
    return label.strip().casefold()


def _has_definition(graph: Graph, uri: URIRef) -> bool:
    for lit in graph.objects(uri, SKOS.definition):
        if str(lit).strip():
            return True
    return False


def _is_noisy(graph: Graph, uri: URIRef) -> bool:
    hay = str(uri).casefold()
    for n in graph.objects(uri, SKOS.notation):
        hay += " " + str(n).casefold()
    return any(tok in hay for tok in NOISE_TOKENS)


def pick_survivor(graph: Graph, candidates: list[URIRef]) -> URIRef:
    ranked = sorted(
        candidates,
        key=lambda u: (
            0 if _has_definition(graph, u) else 1,
            1 if _is_noisy(graph, u) else 0,
            str(u),
        ),
    )
    return ranked[0]


def dedupe_thesaurus_graph(graph: Graph) -> tuple[Graph, DedupStats]:
    concepts = list(graph.subjects(RDF.type, SKOS.Concept))
    groups: dict[tuple[str, str], list[URIRef]] = defaultdict(list)
    for uri in concepts:
        labels = list(graph.objects(uri, SKOS.prefLabel))
        if not labels:
            continue
        label = norm_label(str(labels[0]))
        broaders = list(graph.objects(uri, SKOS.broader))
        parent_key = str(broaders[0]) if broaders else "TOP"
        groups[(label, parent_key)].append(URIRef(uri))

    replace: dict[URIRef, URIRef] = {}
    samples: list[tuple[str, str, str]] = []
    for (label, _), members in groups.items():
        if len(members) < 2:
            continue
        survivor = pick_survivor(graph, members)
        for m in members:
            if m != survivor:
                replace[m] = survivor
                if len(samples) < 40:
                    samples.append((str(m), str(survivor), label))

    out = Graph()
    for prefix, ns in graph.namespaces():
        out.bind(prefix, ns)
    losers = set(replace)
    for s, p, o in graph:
        if s in losers:
            continue
        if o in replace:
            o = replace[o]
        out.add((s, p, o))

    after = len(list(out.subjects(RDF.type, SKOS.Concept)))
    stats = DedupStats(
        before_concepts=len(concepts),
        after_concepts=after,
        dropped=len(replace),
        samples=samples,
    )
    return out, stats


def format_dedup_report(framework: str, stats: DedupStats) -> str:
    lines = [
        f"## {framework}",
        f"- before concepts: {stats.before_concepts}",
        f"- after concepts: {stats.after_concepts}",
        f"- dropped: {stats.dropped}",
        "",
        "| loser | survivor | prefLabel |",
        "|-------|----------|-----------|",
    ]
    for loser, survivor, label in stats.samples:
        lines.append(f"| `{loser}` | `{survivor}` | {label} |")
    lines.append("")
    return "\n".join(lines)
```

Notes for implementer:
- When rewriting, never keep a triple whose subject is a loser.
- Prefer copying into a new `Graph` (as above) over in-place delete.

- [ ] **Step 4: Run tests — expect PASS**

Run: `uv run pytest services/ingest/tests/test_thesaurus_dedup.py -v`  
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add services/ingest/thesaurus_dedup.py services/ingest/tests/test_thesaurus_dedup.py
git commit -m "$(cat <<'EOF'
feat(ingest): add thesaurus same-parent dedupe helper

EOF
)"
```

---

### Task 2: CLI `thesaurus-dedup`

**Files:**
- Modify: `services/ingest/cli.py`
- Create (on run): `services/ingest/mapping/thesaurus-dedup-report.md`

**Interfaces:**
- Consumes: `dedupe_thesaurus_graph`, `format_dedup_report` from Task 1
- Produces: typer command `thesaurus_dedup(framework: str = "all", dry_run: bool = False) -> None`
- Paths: `THESAURUS / f"{fw}.ttl"` for `fw in ("etom", "sid")`

- [ ] **Step 1: Add command to `cli.py`**

Append (keep existing imports; add):

```python
from rdflib import Graph

from services.ingest.thesaurus_dedup import dedupe_thesaurus_graph, format_dedup_report


@app.command("thesaurus-dedup")
def thesaurus_dedup(
    framework: str = typer.Option("all", help="etom|sid|all"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Report only; do not write TTL"),
) -> None:
    """Collapse same prefLabel + same broader duplicates in eTOM/SID SKOS TTL."""
    targets = ["etom", "sid"] if framework == "all" else [framework]
    if any(t not in ("etom", "sid") for t in targets):
        typer.echo("framework must be etom, sid, or all", err=True)
        raise typer.Exit(1)

    report_parts = [
        "# Thesaurus dedup report",
        "",
        f"dry_run: {dry_run}",
        "",
    ]
    for fw in targets:
        path = THESAURUS / f"{fw}.ttl"
        if not path.exists():
            typer.echo(f"missing {path}", err=True)
            raise typer.Exit(1)
        g = Graph()
        g.parse(path, format="turtle")
        out, stats = dedupe_thesaurus_graph(g)
        typer.echo(
            f"{fw}: {stats.before_concepts} → {stats.after_concepts} "
            f"(dropped {stats.dropped})"
        )
        report_parts.append(format_dedup_report(fw, stats))
        if not dry_run:
            out.serialize(destination=path, format="turtle")

    report_path = REPO / "services" / "ingest" / "mapping" / "thesaurus-dedup-report.md"
    report_path.write_text("\n".join(report_parts) + "\n", encoding="utf-8")
    typer.echo(f"report: {report_path}")
```

- [ ] **Step 2: Dry-run smoke**

Run: `uv run ots-ingest thesaurus-dedup --dry-run`  
Expected: prints etom/sid before→after counts; writes report; TTL content unchanged (`git diff --stat data/thesaurus/` empty for TTL).

- [ ] **Step 3: Commit CLI only (no TTL apply yet)**

```bash
git add services/ingest/cli.py services/ingest/mapping/thesaurus-dedup-report.md
git commit -m "$(cat <<'EOF'
feat(ingest): add ots-ingest thesaurus-dedup CLI

EOF
)"
```

---

### Task 3: Apply Phase A to shipped TTL

**Files:**
- Modify: `data/thesaurus/etom.ttl`, `data/thesaurus/sid.ttl`
- Modify: `services/ingest/mapping/thesaurus-dedup-report.md`

- [ ] **Step 1: Apply**

Run: `uv run ots-ingest thesaurus-dedup`  
Expected: dropped > 0 for both; report lists samples.

- [ ] **Step 2: Sanity — cross-parent “Final” still multiple**

```bash
uv run python - <<'PY'
from rdflib import RDF, SKOS, Graph
g = Graph(); g.parse("data/thesaurus/sid.ttl", format="turtle")
finals = []
for c in g.subjects(RDF.type, SKOS.Concept):
    labs = [str(x) for x in g.objects(c, SKOS.prefLabel)]
    if any(x.casefold() == "final" for x in labs):
        br = list(g.objects(c, SKOS.broader))
        finals.append((str(c), str(br[0]) if br else "TOP"))
print("Final concepts:", len(finals), "unique parents:", len({p for _, p in finals}))
assert len({p for _, p in finals}) > 1
PY
```

Expected: multiple Final concepts under different parents.

- [ ] **Step 3: Commit data + report**

```bash
git add data/thesaurus/etom.ttl data/thesaurus/sid.ttl services/ingest/mapping/thesaurus-dedup-report.md
git commit -m "$(cat <<'EOF'
chore(thesaurus): dedupe eTOM/SID same-parent duplicate concepts

EOF
)"
```

---

### Task 4: Phase B — emit-time skip for etom/sid

**Files:**
- Modify: `services/ingest/emitters/skos.py`
- Create: `services/ingest/tests/test_skos_emit_dedupe.py`

**Interfaces:**
- Consumes: `ProcessElement` / `DataEntity` with `.id`, `.name`, `.parent_id`, `.description`
- Produces: `emit(...)` unchanged signature `-> Graph`; for `framework in ("etom", "sid")` skips duplicate `(name.strip().casefold(), parent_id or "")`

- [ ] **Step 1: Failing emit tests**

```python
# services/ingest/tests/test_skos_emit_dedupe.py
from pathlib import Path

from rdflib import RDF, SKOS

from services.ingest.emitters.skos import emit
from services.ingest.models import Framework, ProcessElement


def _el(id: str, name: str, parent: str | None) -> ProcessElement:
    return ProcessElement(
        id=id,
        framework=Framework.ETOM,
        level=2,
        name=name,
        parent_id=parent,
    )


def test_etom_emit_skips_same_name_parent(tmp_path: Path):
    els = [
        _el("1", "Root", None),
        _el("1.1", "Dup", "1"),
        _el("1.1.diagram", "Dup", "1"),
        _el("1.2", "Other", "1"),
    ]
    g = emit("etom", els, tmp_path / "etom.ttl")
    labels = [
        str(o)
        for s in g.subjects(RDF.type, SKOS.Concept)
        for o in g.objects(s, SKOS.prefLabel)
    ]
    assert labels.count("Dup") == 1
    assert labels.count("Other") == 1


def test_apqc_emit_keeps_same_name_parent(tmp_path: Path):
    els = [
        ProcessElement(id="1", framework=Framework.APQC, level=1, name="Root"),
        ProcessElement(
            id="1.1", framework=Framework.APQC, level=2, name="Dup", parent_id="1"
        ),
        ProcessElement(
            id="1.2", framework=Framework.APQC, level=2, name="Dup", parent_id="1"
        ),
    ]
    g = emit("apqc", els, tmp_path / "apqc.ttl")
    labels = [
        str(o)
        for s in g.subjects(RDF.type, SKOS.Concept)
        for o in g.objects(s, SKOS.prefLabel)
    ]
    assert labels.count("Dup") == 2
```

- [ ] **Step 2: Run — expect FAIL on etom test**

Run: `uv run pytest services/ingest/tests/test_skos_emit_dedupe.py -v`  
Expected: `test_etom_emit_skips_same_name_parent` FAIL (two Dup)

- [ ] **Step 3: Implement skip in `skos.emit`**

Inside the element loop:

```python
seen: set[tuple[str, str]] = set()
# ...
for element in elements:
    if framework in ("etom", "sid"):
        key = (element.name.strip().casefold(), element.parent_id or "")
        if key in seen:
            continue
        seen.add(key)
    # existing add triples...
```

- [ ] **Step 4: Run — expect PASS**

Run: `uv run pytest services/ingest/tests/test_skos_emit_dedupe.py services/ingest/tests/test_thesaurus_dedup.py -v`  
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add services/ingest/emitters/skos.py services/ingest/tests/test_skos_emit_dedupe.py
git commit -m "$(cat <<'EOF'
feat(ingest): skip etom/sid same name+parent on SKOS emit

EOF
)"
```

---

### Task 5: Docs + archive PB-032

**Files:**
- Modify: `docs/OPERATIONS.md`
- Modify: `docs/SPECS.md`
- Modify: `docs/UserManual.md`
- Modify: `docs/PRODUCT_BACKLOG.md`
- Modify: `docs/PRODUCT_ARCHIVE.md`

- [ ] **Step 1: OPERATIONS — thesaurus refresh after TTL change**

Add near Fuseki / data paths:

```markdown
### Refresh eTOM/SID thesaurus in Fuseki

`ensure_thesaurus_loaded` only PUTs when the named graph is empty. After
`ots-ingest thesaurus-dedup` (or re-emit), force-replace:

```bash
# example: etom — repeat for sid
curl -u admin:admin -X PUT \
  --data-binary @data/thesaurus/etom.ttl \
  -H "Content-Type: text/turtle" \
  "http://localhost:3030/ots/data?graph=urn:ots:thesaurus:etom"
```

Or DELETE the graph in Fuseki UI, then trigger a thesaurus search in the app so disk TTL reloads.
```

Confirm graph URI matches `fuseki_client.thesaurus_graph_uri` (read that helper; use exact string).

- [ ] **Step 2: SPECS + UserManual — one line each**

SPECS (ingestion / thesaurus bullet): note `ots-ingest thesaurus-dedup` collapses same-parent eTOM/SID dups; emit skips reintroduction.

UserManual (ingest commands list near `validate`):

```bash
uv run ots-ingest thesaurus-dedup --dry-run
uv run ots-ingest thesaurus-dedup
```

- [ ] **Step 3: Archive PB-032**

- Remove PB-032 row from `PRODUCT_BACKLOG.md` P2 table; update Suggested next (drop PB-032).
- Add to `PRODUCT_ARCHIVE.md` with date 2026-08-19 and evidence: CLI, report path, spec path, emit skip.

- [ ] **Step 4: Commit**

```bash
git add docs/OPERATIONS.md docs/SPECS.md docs/UserManual.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md
git commit -m "$(cat <<'EOF'
docs: archive PB-032 thesaurus dedup

EOF
)"
```

---

## Spec coverage self-review

| Spec requirement | Task |
|------------------|------|
| Phase A post-pass CLI dry-run + apply | 2, 3 |
| Merge key prefLabel + broader | 1 |
| Never cross-parent | 1 tests |
| Survivor heuristics | 1 |
| Remap children / drop losers | 1 |
| Report markdown | 2, 3 |
| Phase B emit skip etom/sid | 4 |
| APQC unchanged | 4 test |
| OPERATIONS Fuseki note | 5 |
| SPECS/UserManual + archive | 5 |
| Unit tests same/diff broader | 1 |

## Placeholder scan

None — code, commands, paths concrete.

## Type consistency

- `DedupStats`, `dedupe_thesaurus_graph`, `format_dedup_report`, `pick_survivor`, `norm_label` used consistently Tasks 1–2.
- `emit(framework, elements, out_path) -> Graph` unchanged externally; internal skip only.
