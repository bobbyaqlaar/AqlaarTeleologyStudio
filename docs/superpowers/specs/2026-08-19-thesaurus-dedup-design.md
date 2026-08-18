# eTOM/SID Thesaurus Dedup — Design Spec

**Date:** 2026-08-19  
**Status:** Approved  
**Backlog:** PB-032 (dedup minor eTOM/SID thesaurus duplicate concepts)  
**Builds on:** MODA parsers → `skos.emit`; `data/thesaurus/etom.ttl` (~3199) / `sid.ttl` (~5125); plan note “element page + diagram page share name”  
**Phased:** A = post-pass on shipped TTL (now); B = emit-time filter (same slice, after A)

---

## Goal

Reduce thesaurus search noise from duplicate `skos:Concept` URIs that share the same **prefLabel under the same parent**, without merging legitimate cross-branch homonyms (e.g. SID “Final” under different ABEs).

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Slice order | **Phase A** post-pass cleanup → **Phase B** emit-time prevention |
| Merge key | Same `skos:prefLabel` (lang-insensitive) **and** same `skos:broader` (or both top-level) |
| Cross-parent same label | **Never** merge |
| Survivor selection | Prefer concept with `skos:definition` if only one has it; else prefer URI / notation without diagram-noise tokens; else deterministic lowest URI string |
| Dropped concepts | Remove triples; rewrite any `skos:broader` / `skos:narrower` / `skos:related` pointing at dropped → survivor |
| Frameworks | `etom` + `sid` only this slice |
| APQC / schema / dc | Out of scope |
| LLM / semantic merge | Out of scope |
| Human YAML gate | Report only (auto-apply safe rule); no per-row approval required |

---

## Phase A — Post-pass

### CLI

`uv run ots-ingest thesaurus-dedup [--framework etom|sid|all] [--dry-run]`

Default: both etom + sid; writes TTL in place (or via temp + replace); always writes report.

### Algorithm

1. Parse TTL with rdflib.  
2. Group concepts by `(prefLabel_norm, broader_uri_or_TOP)`.  
3. Groups size > 1 → pick survivor; map losers → survivor.  
4. Rewrite graph: delete loser subjects; remape object refs; keep scheme membership.  
5. Serialize TTL; write `mapping/thesaurus-dedup-report.md` with before/after counts and sample drops.

### Survivor heuristics (ordered)

1. Has non-empty `skos:definition` over empty.  
2. Notation / URI does **not** match noise patterns: `diagram`, `$diagram`, `zTemplate`, `unused` (case-insensitive).  
3. Lexicographically smallest URI (stable).

### Ops

- After apply: note in OPERATIONS — restart/re-init Fuseki thesaurus graphs (or document `initialize` path) so search picks up new TTL.  
- Dry-run prints counts without writing.

---

## Phase B — Emit-time filter

In MODA parse and/or `skos.emit` path used by `ots-ingest emit` for etom/sid:

1. Skip elements already filtered as noise in parser (align with existing moda noise filters if any).  
2. When emitting: if a concept with same `(name, parent_id)` was already emitted, **skip** the duplicate (log count).  
3. Ensures next full re-emit does not reintroduce Phase A dups.

Do **not** change APQC emit behavior.

---

## Out of scope

- Merging different parents with same label  
- Changing concept URIs of survivors (keep one existing URI)  
- Fuseki live SPARQL delete (file-level TTL is source of truth)  
- Auto CI fail on new dups (optional follow-up: check command)

---

## Done when

- [ ] `thesaurus-dedup` CLI: dry-run + apply for etom/sid  
- [ ] Report written; concept counts drop for same-parent dups; cross-parent homonyms remain  
- [ ] Emit-time skip for same name+parent on etom/sid  
- [ ] OPERATIONS note for Fuseki thesaurus refresh  
- [ ] SPECS/UserManual brief note; PB-032 archived  
- [ ] Unit test: tiny graph with 2 same-label same-broader → 1 survivor; different broader → 2 kept

---

## Spec self-review

- Safe merge key locked (no SID “Final” collapse).  
- Phase A then B locked.  
- No LLM / no APQC.  
- Survivor rules deterministic.
