# PB-014 Industry Agent LLM Refine + Seed Sync — Implementation Plan

> **Status:** Implemented 2026-08-16  
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add opt-in `--llm-refine` for draft stream mappings and `sync-seeds` / `check-seeds` to refresh Schema.org/DC SKOS thesauri inside `ots-industry-agent`.

**Architecture:** Heuristics stay default. `refine.py` post-processes draft proposals via shared `services.api.llm.generate_json`. `seeds.py` fetches published dumps, filters a fixed allowlist, atomically writes `schema.ttl` / `dc.ttl` + `.seed_manifest.json`.

**Tech Stack:** Python, Typer, PyYAML, httpx, `services.api.llm`, existing industry_agent pipeline.

**Spec:** `docs/superpowers/specs/2026-08-16-industry-agent-llm-seeds-design.md`

## Global Constraints

- Reuse `services.api.llm.generate_json` / `LlmUnavailable` — no parallel LLM client.
- Never overwrite mappings lacking `AGENT-GENERATED DRAFT`.
- `--llm-refine` without usable LLM creds → exit 1 before industry writes.
- Mid-industry LLM failure → keep heuristic, warn, continue.
- Seed allowlist fixed: Schema Organization/Person/Product/SoftwareApplication/Order; DC Agent/BibliographicResource/creator/subject/created.
- No live seed fetch from API/workshop path.
- DRY: extend `cli.py` / `agent.py`; new files only `refine.py` and `seeds.py`.
- Default `sync` / `check` behavior unchanged without new flags.

---

## File map

| File | Responsibility |
|------|----------------|
| `services/ingest/industry_agent/refine.py` | Validate + LLM refine draft mapping |
| `services/ingest/industry_agent/seeds.py` | Fetch, subset, emit TTL, manifest |
| `services/ingest/industry_agent/agent.py` | Plumb `llm_refine` into `sync_industry` / `sync_all` |
| `services/ingest/industry_agent/cli.py` | `--llm-refine`, `sync-seeds`, `check-seeds` |
| `services/ingest/industry_agent/tests/test_refine.py` | Validation + fallback tests |
| `services/ingest/industry_agent/tests/test_seeds.py` | Allowlist emit + check exit codes |
| `services/ingest/industry_agent/README.md` | Document flags |
| `docs/OPERATIONS.md`, `docs/SPECS.md`, backlog archive | Docs + close PB-014 |

---

### Task 1: `refine.py` validation + LLM refine (pure + mocked)

**Files:**
- Create: `services/ingest/industry_agent/refine.py`
- Create: `services/ingest/industry_agent/tests/test_refine.py`
- Test: pytest under `services/ingest` or repo root

**Interfaces:**
- Consumes: `propose_streams` output shape; `STREAM_RULES` function units; `generate_json`
- Produces:
  - `VALID_FUNCTION_UNITS: frozenset[str]`
  - `def validate_proposal(proposal: dict, allowed_prefixes: set[str]) -> list[str]` — error messages
  - `async def refine_with_llm(proposal: dict, categories: list[tuple[str, str]]) -> dict`
  - `def refine_streams_sync(proposal, categories) -> dict` — wrapper; on failure returns original

- [ ] **Step 1: Write failing tests**

```python
# services/ingest/industry_agent/tests/test_refine.py
from __future__ import annotations

from services.ingest.industry_agent.refine import validate_proposal, refine_streams_sync


def test_validate_rejects_bad_framework() -> None:
    proposal = {
        "o2c": {
            "label": "Order to Cash",
            "subtrees": [
                {
                    "framework": "etom",
                    "prefix": "1",
                    "function_unit": "sales",
                    "max_level": 3,
                }
            ],
        }
    }
    errors = validate_proposal(proposal, {"1", "2"})
    assert any("framework" in e.lower() for e in errors)


def test_validate_rejects_unknown_prefix() -> None:
    proposal = {
        "o2c": {
            "label": "Order to Cash",
            "subtrees": [
                {
                    "framework": "apqc",
                    "prefix": "99.9",
                    "function_unit": "sales",
                    "max_level": 3,
                }
            ],
        }
    }
    errors = validate_proposal(proposal, {"1", "2"})
    assert errors


def test_refine_streams_sync_falls_back_on_llm_error(monkeypatch) -> None:
    from services.ingest.industry_agent import refine as refine_mod

    async def boom(*_a, **_k):
        from services.api.llm import LlmUnavailable

        raise LlmUnavailable("nope")

    monkeypatch.setattr(refine_mod, "generate_json", boom)
    draft = {
        "o2c": {"label": "Order to Cash", "subtrees": []},
        "p2p": {"label": "Procure to Pay", "subtrees": []},
        "c2m": {"label": "Concept to Market", "subtrees": []},
        "h2r": {"label": "Hire to Retire", "subtrees": []},
        "t2r": {"label": "Trouble to Resolve", "subtrees": []},
    }
    out = refine_streams_sync(draft, [("1", "Sales")])
    assert out == draft
```

- [ ] **Step 2: Run tests — expect fail/import error**

```bash
cd /path/to/OTS && uv run --with pytest python -m pytest services/ingest/industry_agent/tests/test_refine.py -v
```

Expected: FAIL (module missing).

- [ ] **Step 3: Implement `refine.py`**

```python
"""Optional LLM refinement of agent-draft stream mappings."""

from __future__ import annotations

import asyncio
import logging

from services.api.llm import LlmUnavailable, generate_json
from services.ingest.industry_agent.mapping import STREAM_LABELS, STREAM_ORDER, STREAM_RULES

logger = logging.getLogger(__name__)

VALID_FUNCTION_UNITS: frozenset[str] = frozenset(fu for _, fu, _ in STREAM_RULES)

REFINE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        stream: {
            "type": "object",
            "required": ["label", "subtrees"],
            "properties": {
                "label": {"type": "string"},
                "subtrees": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["framework", "prefix", "function_unit", "max_level"],
                        "properties": {
                            "framework": {"type": "string"},
                            "prefix": {"type": "string"},
                            "function_unit": {"type": "string"},
                            "max_level": {"type": "integer"},
                        },
                    },
                },
            },
        }
        for stream in STREAM_ORDER
    },
    "required": list(STREAM_ORDER),
    "additionalProperties": False,
}


def validate_proposal(proposal: dict, allowed_prefixes: set[str]) -> list[str]:
    errors: list[str] = []
    for stream in STREAM_ORDER:
        block = proposal.get(stream)
        if not isinstance(block, dict):
            errors.append(f"{stream}: missing block")
            continue
        for i, sub in enumerate(block.get("subtrees") or []):
            if sub.get("framework") != "apqc":
                errors.append(f"{stream}[{i}]: framework must be apqc")
            if sub.get("function_unit") not in VALID_FUNCTION_UNITS:
                errors.append(f"{stream}[{i}]: invalid function_unit")
            prefix = sub.get("prefix")
            if not prefix or str(prefix) not in allowed_prefixes:
                errors.append(f"{stream}[{i}]: prefix not in category set")
            max_level = sub.get("max_level")
            if not isinstance(max_level, int) or max_level < 1:
                errors.append(f"{stream}[{i}]: max_level must be positive int")
    return errors


async def refine_with_llm(
    proposal: dict, categories: list[tuple[str, str]]
) -> dict:
    allowed = {cid for cid, _ in categories}
    cat_lines = "\n".join(f"- {cid}: {name}" for cid, name in categories)
    system = (
        "You refine APQC industry value-stream subtree mappings for OTS. "
        "Respond with JSON only matching the schema. "
        "framework must always be apqc. "
        f"function_unit must be one of: {sorted(VALID_FUNCTION_UNITS)}. "
        "prefix must be one of the provided category ids (use the id, not the name). "
        "Fill empty streams when categories exist. Keep labels from the draft when sensible."
    )
    user = (
        f"Categories (id: name):\n{cat_lines}\n\n"
        f"Heuristic draft JSON:\n{proposal}\n"
    )
    payload, _source = await generate_json(system, user, REFINE_SCHEMA, max_tokens=4096)
    # Ensure labels exist
    for stream in STREAM_ORDER:
        if stream in payload and "label" not in payload[stream]:
            payload[stream]["label"] = STREAM_LABELS[stream]
    errors = validate_proposal(payload, allowed)
    if errors:
        raise ValueError("; ".join(errors))
    return payload


def refine_streams_sync(
    proposal: dict, categories: list[tuple[str, str]]
) -> dict:
    try:
        return asyncio.run(refine_with_llm(proposal, categories))
    except (LlmUnavailable, ValueError, Exception) as exc:
        logger.warning("LLM refine failed; keeping heuristic draft: %s", exc)
        return proposal
```

Note: building `REFINE_SCHEMA` with dict comprehension inside literal may need a helper loop for clarity — implement cleanly.

- [ ] **Step 4: Run tests — expect pass**

```bash
uv run --with pytest python -m pytest services/ingest/industry_agent/tests/test_refine.py -v
```

- [ ] **Step 5: Commit**

```bash
git add services/ingest/industry_agent/refine.py services/ingest/industry_agent/tests/
git commit -m "feat(ingest): LLM refine helper for industry stream drafts"
```

---

### Task 2: Plumb `--llm-refine` through agent + CLI

**Files:**
- Modify: `services/ingest/industry_agent/agent.py`
- Modify: `services/ingest/industry_agent/cli.py`
- Modify: `services/ingest/industry_agent/tests/test_refine.py` (optional CLI/creds test)

**Interfaces:**
- Consumes: `refine_streams_sync`, `AGENT_DRAFT_MARKER`, `propose_streams`
- Produces: `sync_industry(..., llm_refine: bool = False)`, `sync_all(..., llm_refine: bool = False)`

- [ ] **Step 1: Add helper to detect LLM availability**

In `refine.py` or `cli.py`:

```python
def llm_credentials_available() -> bool:
    import os
    return bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("ANTHROPIC_API_KEY"))
```

- [ ] **Step 2: Change `sync_industry` signature and mapping write path**

Replace:

```python
_write_streams_yaml(slug, label, propose_streams(elements))
```

With:

```python
proposal = propose_streams(elements)
if llm_refine:
    categories = [
        (e.id, e.name or "")
        for e in elements
        if e.level in (1, 2)
    ]
    # Also allow prefixes via _to_prefix for validation — pass both raw ids and prefixes
    from services.ingest.industry_agent.mapping import _to_prefix
    allowed_ids = {e.id for e in elements if e.level in (1, 2)}
    allowed_prefixes = {_to_prefix(i) for i in allowed_ids} | allowed_ids
    # refine_streams_sync validates against allowed_prefixes — update validate call
    proposal = refine_streams_sync(proposal, [(e.id, e.name or "") for e in elements if e.level in (1, 2)])
_write_streams_yaml(slug, label, proposal)
```

**Important:** Update `validate_proposal` / refine to accept prefixes produced by `_to_prefix` as well as raw ids (categories list should include both, or validation should map prefixes). Spec: prefix must be from category set — use `_to_prefix(cid)` values in `allowed_prefixes`.

Adjust `refine_with_llm` validation:

```python
allowed_prefixes = {_to_prefix(cid) for cid, _ in categories} | {cid for cid, _ in categories}
```

- [ ] **Step 3: Pass `llm_refine` through `sync_all`**

```python
def sync_all(*, force: bool = False, llm_refine: bool = False) -> list[IndustryResult]:
    ...
    sync_industry(pdf, slug, label, force=force, manifest=manifest, llm_refine=llm_refine)
```

- [ ] **Step 4: CLI flag**

```python
def sync(
    industry: str = typer.Option(None, help="single industry slug; omit for all"),
    all: bool = typer.Option(False, "--all", help="sync every discovered industry"),
    force: bool = typer.Option(False, help="re-emit even if the PDF is unchanged"),
    llm_refine: bool = typer.Option(
        False, "--llm-refine", help="optional LLM pass over AGENT-GENERATED DRAFT mappings"
    ),
) -> None:
    if llm_refine and not llm_credentials_available():
        typer.echo(
            "--llm-refine requires OPENROUTER_API_KEY or ANTHROPIC_API_KEY",
            err=True,
        )
        raise typer.Exit(1)
    ...
    sync_industry(..., force=force, llm_refine=llm_refine)
    # or sync_all(force=force, llm_refine=llm_refine)
```

- [ ] **Step 5: Test creds gate**

```python
def test_cli_llm_refine_requires_creds(monkeypatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from typer.testing import CliRunner
    from services.ingest.industry_agent.cli import app
    result = CliRunner().invoke(app, ["sync", "--industry", "retail", "--llm-refine"])
    assert result.exit_code == 1
    assert "OPENROUTER" in (result.stdout + result.stderr) or "ANTHROPIC" in (result.stdout + result.stderr)
```

(If retail unknown without ReferenceDocs, assert message about creds before industry lookup — order CLI checks so creds run first.)

- [ ] **Step 6: Commit**

```bash
git add services/ingest/industry_agent/agent.py services/ingest/industry_agent/cli.py services/ingest/industry_agent/refine.py services/ingest/industry_agent/tests/
git commit -m "feat(ingest): wire --llm-refine into industry-standards sync"
```

---

### Task 3: `seeds.py` emit + manifest + CLI

**Files:**
- Create: `services/ingest/industry_agent/seeds.py`
- Create: `services/ingest/industry_agent/tests/test_seeds.py`
- Modify: `services/ingest/industry_agent/cli.py`

**Interfaces:**
- Consumes: httpx; `THESAURUS` path from agent
- Produces:
  - `SCHEMA_TYPES: list[tuple[str, str]]` — (local_slug, schema.org name)
  - `DC_TERMS: list[tuple[str, str, str]]` — (local_slug, prefLabel, dcterms local name)
  - `def emit_schema_ttl(types_meta: dict[str, str]) -> str`
  - `def emit_dc_ttl(...) -> str`
  - `def sync_seeds(*, force: bool = False) -> dict`
  - `def check_seeds() -> list[dict]` — statuses for exit code

- [ ] **Step 1: Failing unit test for TTL emit (no network)**

```python
from services.ingest.industry_agent.seeds import emit_schema_ttl, SCHEMA_ALLOWLIST

def test_emit_schema_ttl_contains_order() -> None:
    labels = {name: name for _, name in SCHEMA_ALLOWLIST}
    ttl = emit_schema_ttl(labels)
    assert "schema:Order" in ttl
    assert "skos:exactMatch" in ttl
    assert "thes:schema" in ttl
```

- [ ] **Step 2: Implement emit helpers matching current `schema.ttl` / `dc.ttl` shape**

Keep URI pattern `http://ots.local/thesaurus/schema/{Name}` and `dcterms:` exactMatch.

- [ ] **Step 3: Implement fetch + sync with atomic write**

```python
SCHEMA_JSONLD_URL = "https://schema.org/version/latest/schemaorg-current-https.jsonld"
# DCMI: use a stable terms turtle URL documented in module docstring

def sync_seeds(*, force: bool = False) -> dict:
    # 1. GET schema JSON-LD; hash body
    # 2. Extract @graph entries where @id ends with allowlisted types; get rdfs:label if present
    # 3. GET DCMI terms; extract allowlisted
    # 4. If not force and manifest hashes match → return {"status": "unchanged"}
    # 5. Write schema.ttl.tmp / dc.ttl.tmp → replace
    # 6. Update data/thesaurus/.seed_manifest.json
```

If Schema.org JSON-LD structure is awkward in practice, fallback documented in code: keep allowlist labels from constants and only verify remote document contains those `@id`s (still refresh prefLabels when found). **Do not expand allowlist.**

- [ ] **Step 4: `check_seeds`**

Compare manifest hash to freshly fetched (or file mtime + embedded hash). Exit semantics in CLI.

- [ ] **Step 5: CLI commands**

```python
@app.command("sync-seeds")
def sync_seeds_cmd(force: bool = typer.Option(False, "--force")) -> None:
    ...

@app.command("check-seeds")
def check_seeds_cmd() -> None:
    ...
```

- [ ] **Step 6: Network test optional**

```python
@pytest.mark.skipif(os.getenv("OTS_SEED_NET") != "1", reason="set OTS_SEED_NET=1")
def test_sync_seeds_live():
    ...
```

- [ ] **Step 7: Commit**

```bash
git add services/ingest/industry_agent/seeds.py services/ingest/industry_agent/cli.py services/ingest/industry_agent/tests/test_seeds.py
git commit -m "feat(ingest): sync-seeds and check-seeds for Schema.org/DC thesauri"
```

---

### Task 4: Docs + archive PB-014

**Files:**
- Modify: `services/ingest/industry_agent/README.md`
- Modify: `docs/OPERATIONS.md`
- Modify: `docs/SPECS.md` (agents / thesaurus one-liner)
- Modify: `docs/PRODUCT_BACKLOG.md` (remove PB-014)
- Modify: `docs/PRODUCT_ARCHIVE.md` (add PB-014)
- Modify: spec status → Implemented

- [ ] **Step 1: README** — document `--llm-refine`, `sync-seeds`, `check-seeds`; note credentials; note curated YAML protection.

- [ ] **Step 2: OPERATIONS** — short subsection under agents / reference data.

- [ ] **Step 3: SPECS** — thesaurus frameworks remain discoverable; seed refresh via industry agent.

- [ ] **Step 4: Move PB-014 to archive** with date + evidence (`refine.py`, `seeds.py`, CLI flags).

- [ ] **Step 5: Commit**

```bash
git add services/ingest/industry_agent/README.md docs/
git commit -m "docs: PB-014 LLM refine and seed sync; archive backlog item"
```

---

## Spec coverage checklist

| Spec item | Task |
|-----------|------|
| `--llm-refine` opt-in | Task 2 |
| Reuse `generate_json` | Task 1 |
| Draft-only / DRAFT marker | Task 2 (`_write_streams_yaml` unchanged guard) |
| Creds exit 1 | Task 2 |
| Fallback on LLM fail | Task 1 |
| `sync-seeds` / `check-seeds` | Task 3 |
| Allowlist + atomic write + manifest | Task 3 |
| Docs + archive PB-014 | Task 4 |

## Self-review notes

- Prefix validation must include `_to_prefix` forms (Task 2 callout).
- No TBD left; Schema.org parse may use verify-ids + constant labels fallback if JSON-LD varies.
