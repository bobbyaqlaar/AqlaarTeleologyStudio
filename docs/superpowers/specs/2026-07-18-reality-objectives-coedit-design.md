# Reality ↔ Objectives + Scoped Co-Edit

**Date:** 2026-07-18  
**Status:** Implemented  
**Builds on:** Phase 1 design, Workshop/Alignment Phase 2 design

## Summary

Interview-ready UX so consultants and function-scoped stakeholders customize industry baselines to enterprise reality while continuously seeing teleology (goals/gaps/ambitions) versus what is implemented.

## Decisions

| Topic | Choice |
|-------|--------|
| Co-edit | Consultant + stakeholder; stakeholder limited to assigned function units |
| Primary compare surface | New **Reality ↔ Objectives** workspace |
| Interview presenter | Workshop mode upgraded with teleology chips, baseline-diff badge, scoped inline edit |
| Baseline source | Re-read industry BPMN from disk (no snapshot table) |
| Full BPMN XML save | Consultant only; stakeholders edit element meta (function/systems/label) |

## Surfaces

| Route | Role |
|-------|------|
| `/engagements/[id]/reality` | Three panes: Baseline \| Reality \| Objectives + alignment strip |
| `/engagements/[id]/workshop` | Step slides show objective chips + scoped editors |
| Process / Ontology sidebars | Compact Objectives panel |

## API

| Endpoint | Role |
|----------|------|
| `GET /api/v1/reality/{eng}/{stream}` | Compare payload (baseline, reality, objectives, diff, alignment slice) |
| Process/ontology/teleology mutations | Enforce `scope.py` function-unit checks via `X-OTS-Function-Units` + role |

## Permission model

- `canEditAll` — consultant
- `canEditUnit(unit)` — consultant or stakeholder with unit in scope (null = stream-level OK)
- `canEditElement(unit)` — untagged elements consultant-only; else same as unit check

Stakeholders cannot load baselines, run agents, or save full BPMN XML.

## Acceptance (shipped)

- Finance/sales-scoped stakeholder can PATCH in-scope element meta; out-of-scope returns 403
- Reality page populates three panes for a loaded stream
- Workshop step slide shows teleology chips and baseline-diff badge when applicable
