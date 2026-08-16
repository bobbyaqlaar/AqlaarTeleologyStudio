# Industry-standards agent: LLM mapping refine + seed vocab refresh — Design

**Date:** 2026-08-16  
**Status:** Implemented  
**Backlog:** PB-014 (both slices) — archived  
**Builds on:** `services/ingest/industry_agent`, `services/api/llm.py`, workshop seed vocab (`schema.ttl` / `dc.ttl`)

---

## 1. Problem

The industry-standards agent drafts `streams_{slug}.yaml` with keyword heuristics. Empty or thin streams (e.g. education `c2m`/`t2r`) need a sharper optional pass when LLM credentials exist. Separately, curated Schema.org / Dublin Core SKOS seeds must stay refreshable from published dumps without a second agent — same home as industry sync.

## 2. Goals / non-goals

### Goals

- **A:** Opt-in `--llm-refine` on `ots-industry-agent sync` to refine **draft** mappings via shared `generate_json`.
- **B:** `ots-industry-agent sync-seeds` / `check-seeds` to refresh `data/thesaurus/schema.ttl` and `dc.ttl` from published Schema.org + DCMI sources.
- Heuristics remain the always-on default; CI/cron without flags stays cheap and offline-safe for industry PDF sync.
- DRY: reuse `llm.py`; no parallel HTTP LLM client; no separate seed-maintainer agent.

### Non-goals

- Auto LLM when key present (must pass `--llm-refine`).
- Overwriting human-curated mappings (files without `AGENT-GENERATED DRAFT`).
- Gate 2 OWL reasoner; FIBO / GoodRelations / Wikidata.
- Live vocabulary fetch from API/workshop request path.

## 3. Decisions locked

| Topic | Choice |
|-------|--------|
| Scope | A then B (PB-014 both) |
| LLM trigger | Opt-in `--llm-refine` only |
| Seeds CLI | Same agent: `sync-seeds` (+ `check-seeds`) |
| Approach | Thin modules on existing typer CLI |

## 4. Architecture

### 4.1 File map

| Path | Responsibility |
|------|----------------|
| `industry_agent/cli.py` | `--llm-refine` on `sync`; commands `sync-seeds`, `check-seeds` |
| `industry_agent/agent.py` | Plumb `llm_refine` into sync path |
| `industry_agent/mapping.py` | Unchanged heuristics `propose_streams` |
| `industry_agent/refine.py` | **New.** `refine_with_llm` + JSON schema validation |
| `industry_agent/seeds.py` | **New.** Fetch, subset, emit TTL, manifest |
| `services/api/llm.py` | **Reuse** `generate_json` / `LlmUnavailable` |
| `data/thesaurus/.seed_manifest.json` | Source URL + content hash + timestamp |
| README / OPERATIONS / SPECS | Document flags and seed refresh |
| PRODUCT_BACKLOG → ARCHIVE | Close PB-014 when shipped |

### 4.2 A — LLM refine flow

```
propose_streams(elements)  # heuristic
  → if llm_refine:
       if mapping file exists and lacks AGENT-GENERATED DRAFT → skip refine (curated)
       else:
         try refine_with_llm(draft, L1/L2 categories) via asyncio.run(generate_json)
         validate shape → on failure keep heuristic + warn
  → write streams_{slug}.yaml (still DRAFT if agent-owned)
```

**CLI:**

```bash
uv run ots-industry-agent sync --industry education --llm-refine
uv run ots-industry-agent sync --all --llm-refine --force
```

**Credential rule:** `--llm-refine` with neither OpenRouter nor Claude usable → exit code 1 before sync writes (clear message). Mid-sync `LlmUnavailable` for one industry → keep heuristic for that industry, record problem, continue others.

**JSON schema (conceptual):** same structure as heuristic output:

```json
{
  "type": "object",
  "additionalProperties": {
    "type": "object",
    "required": ["label", "subtrees"],
    "properties": {
      "label": { "type": "string" },
      "subtrees": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["framework", "prefix", "function_unit", "max_level"],
          "properties": {
            "framework": { "const": "apqc" },
            "prefix": { "type": "string" },
            "function_unit": { "type": "string" },
            "max_level": { "type": "integer" }
          }
        }
      }
    }
  }
}
```

**Prompt constraints:** Only use provided category ids as `prefix`; `framework` must be `apqc`; `function_unit` must be from the OTS unit set used in `STREAM_RULES`; prefer filling empty streams when categories exist.

### 4.3 B — Seed vocab refresh

**Allowlist (fixed; matches current TTL):**

- Schema.org: Organization, Person, Product, SoftwareApplication, Order  
- DCMI: Agent, BibliographicResource, creator, subject, created  

**Sources (operator/CI HTTP only):**

- Schema.org current HTTPS JSON-LD (e.g. schemaorg-current-https.jsonld)  
- DCMI terms RDF (Turtle or RDF/XML from dublincore.org)

**Flow:**

```
check-seeds: compare remote/content hash to .seed_manifest.json → exit 1 if drift/missing
sync-seeds [--force]:
  fetch → parse → filter allowlist → emit SKOS TTL (exactMatch) → atomic write
  update .seed_manifest.json
```

**Atomic write:** write `*.ttl.tmp` then rename. On failure, leave previous files intact.

**CLI:**

```bash
uv run ots-industry-agent check-seeds
uv run ots-industry-agent sync-seeds
uv run ots-industry-agent sync-seeds --force
```

## 5. Testing

| Area | Cases |
|------|--------|
| Refine validation | Reject unknown `function_unit` / non-apqc framework / prefix not in category set |
| Refine fallback | Mock `LlmUnavailable` → heuristic unchanged |
| CLI | `--llm-refine` without creds → exit 1 |
| Seeds | Allowlist-only emit; golden snippet for Order + Document labels; check-seeds exit codes |
| Regression | `sync` without flags behavior unchanged (unit or smoke) |

## 6. Documentation

- `industry_agent/README.md` — `--llm-refine`, `sync-seeds` / `check-seeds`  
- `docs/OPERATIONS.md` — optional periodic seed refresh + LLM refine for thin industries  
- `docs/SPECS.md` — one line under agents / thesaurus  
- Archive PB-014 with evidence (commands + files)

## 7. Implementation order

1. `refine.py` + CLI `--llm-refine` + agent plumb + tests  
2. `seeds.py` + `sync-seeds` / `check-seeds` + manifest + tests  
3. Docs + backlog archive  

## 8. Success criteria

- Default `sync` / `check` unchanged without new flags.  
- `--llm-refine` improves or preserves draft quality without touching curated YAML.  
- `sync-seeds` regenerates allowlisted SKOS files; workshop thesaurus discovery still works.  
- Single agent package owns both responsibilities.
