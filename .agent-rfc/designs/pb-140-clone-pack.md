---
status: active
scope:
  - services/templates/publish_gate.py
  - services/templates/clone.py
  - services/api/db_models.py
  - services/api/template_store.py
  - services/api/engagement_pack_store.py
  - services/api/engagements_router.py
  - services/api/migrations/versions/v160d6e7f8a9_engagement_packs.py
  - services/api/tests/test_pack_clone.py
  - services/api/tests/test_engagement_packs.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/OPERATIONS.md
  - docs/review-levers.md
  - docs/superpowers/specs/2026-09-15-template-component-model-design.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-140 — clone a template pack into an engagement

## Problem

`POST /engagements/{id}/packs/{pack_id}/clone` checks that a pack may be used and then answers
`501 Pack clone is not built` (PB-100). Nothing stores a copy, so no engagement can hold template
components, and nothing records which pack version a component came from. That is the first part of
step S7 of the template component model, and the owner's decision 3-A (2026-09-15): clone with
lineage, `derived_from` plus the template version.

Read on `dfdf477`: the `ots` database holds no packs. The 13 packs `ots-templates import-apqc` makes
have 1,472 to 2,146 components each, no axioms and no dependencies, and are all drafts whose licence is
not verified. So no real pack passes the gate until the owner verifies one.

## Owner's decisions, 2026-12-30

1. **Scope:** the copy and its lineage, through the API. No screen changes. Making the screens read the
   clone, and moving the existing engagements over, get their own backlog rows.
2. **Cloning twice:** refused with 409, for the same and for a newer version, naming the version that is
   there, who cloned it and when. Moving to a newer version is a separate action.
3. **An engagement that has work:** allowed. The clone sits in its own tables and touches nothing.
4. **Undo:** a consultant can remove a whole cloned pack. Refused while another cloned pack depends on it.

## Approach

1. **Five tables** (`engagement_packs`, `engagement_components`, `engagement_attributes`,
   `engagement_edges`, `engagement_axioms`), migration `v160d6e7f8a9`. The pack row carries the
   engagement, the template pack id and version, its licence, attribution and source, and who cloned it
   and when. Each element row carries `derived_from`, the template element's id. `derived_from` and
   `pack_id` have no foreign key: saving a pack deletes and re-inserts its rows, and a clone must
   outlive that. Everything cascades from the engagement, as evidence does.
2. **Ids.** A cloned element's id is `<engagement id>.<template id>`. It passes the id rule packs already
   follow, is unique across engagements, and makes a reference into another cloned pack resolve without a
   lookup. The primary key then refuses a second copy by itself.
3. **`services/templates/clone.py`** is a pure function, `Pack` to `Pack`, that rewrites every id and every
   reference: attribute owner, edge ends, axiom anchor, axiom `ref` arguments and `{{ref:…}}` placeholders.
   Dependencies keep naming template packs. Component and edge arguments hold no ids (read in `ots.stottr`).
4. **`services/api/engagement_pack_store.py`** is the only writer of those tables: `clone_pack`,
   `cloned_packs`, `cloned_pack`, `remove_pack`.
5. **The whole pack is copied**, not only the engagement's processes. The spec copies first and sets the
   scope by process afterwards.
6. **Dependencies come too**, in the same transaction. Each must pass the gate itself; its reasons are
   prefixed with its id. One that is already cloned at the same version is used as it is; at another
   version the clone is refused, naming both versions.
7. **Every reason in one answer.** 409 keeps PB-100's shape, a list of sentences.
8. **At the same moment.** The engagement row is locked first, by the same function the participant writes
   use, which also checks that the actor is still a consultant on it. The template pack rows are then read
   under a share lock, so a pack being saved is copied whole, before or after, never half.
9. **Routes**, all in `engagements_router`, behind its membership gate:
   - `POST …/packs/{pack_id}/clone` → 201 and the packs this call copied; consultants.
   - `GET …/packs` → the cloned packs with version, licence, attribution, who, when, and counts.
   - `GET …/packs/{pack_id}` → one of them with its elements, each with `derivedFrom`.
   - `DELETE …/packs/{pack_id}` → 204; consultants. 404 when it is not cloned here.
10. **Audit:** `pack.cloned` for each pack copied, `pack.removed` for each removal.
11. `CloneNotBuilt` and the old entry function in `publish_gate.py` go. The gate stays the one verdict.

**What this accepts.** A dependency stays when the pack that brought it is removed; it can be removed after
it. A stored pack was validated when it was saved, so a clone is not validated again: that would need
maplib at request time, and the rewrite changes only ids. The tests validate and project a clone instead.

**Not here:** screens, Fuseki and BPMN from cloned components, moving existing engagements, comparing a
clone with a newer pack, an action that verifies a licence or publishes a pack, editing cloned elements.

## Invariants

- I1 — a clone equals its template in every stored value except ids, and every id in it belongs to it or to another pack cloned in the same engagement
  - oracle: SQL that joins each clone table to its template table on `derived_from` and compares every shared column, read from the database's own catalog; and the committed golden projection
  - cases: the mini pack, the same pack split in two with a dependency, and the whole imported generic APQC pack
  - enforcement: `test_engagement_packs.py`, in the API step of `ci-python-fastapi.yml`
- I2 — a refused clone writes nothing
  - oracle: row counts of every table in the database, before and after
  - cases: all combinations of the three gate facts, on the pack and on its dependency
  - enforcement: the same test file and CI step
- I3 — an engagement holds at most one copy of a pack
  - oracle: rows counted by SQL after two requests, the second waiting on the first's lock
  - cases: same version, newer version, two requests at one moment; and a removal beside a clone that needs the pack
  - enforcement: the same, and the primary key
- I4 — a clone and its removal change no other work in the engagement and nothing in another
  - oracle: a digest by SQL of every table except the clone's own, the audit log and the engagement's `updated_at`
  - cases: an engagement with processes, goals and steps, beside a second one with the same clone
  - enforcement: the same test file and CI step

## Pillars

- P1 applies — owner-decided on 2026-12-30; this record precedes the code.
- P2 applies — the gate, `load_pack`, its dependency walk, the pack models and the locked engagement read are reused; one module per side (pure, store); no package. Generalising the `template_*` tables was considered and rejected: the catalog's writer replaces all rows of a pack, and a clone's id could then be passed as a template's.
- P3 applies — `agent.template.clone_pack` and `agent.template.remove_clone` through the existing `template_span`, with ids and counts only.
- P4 applies — the invariants above, red first, every new assertion mutated.
- P7 applies — Pydantic V2 models; async handlers with the database work in `asyncio.to_thread`.
- P8 applies — the spans use the vendored tracing module, which takes its endpoint from `OTEL_EXPORTER_OTLP_*`. The API process installs no provider (PB-103), so they reach a collector only when one is.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 applies — pack text is copied as data and returned as JSON. Turtle is stored as text and not parsed or run here.
- P12 n/a — no credential.
- P13 applies — the gate's three facts are unchanged and now also hold for dependencies. The PB-100 test that expected 501 for a clear pack changes, because that was the unbuilt part.
- P14 applies — the knowledge graph is rebuilt. The golden projection and the committed baselines are read, not changed.
- P15 applies — 201 copied, 409 refused with reasons, 404 no such template pack, 404 not cloned here, 403 not a consultant. The two 404s differ in text.
- P16 applies — one transaction: any failure leaves no row and no audit event. A wrong clone is removed and cloned again; deleting the engagement removes what it holds.

## Deviations

none

## Dependencies

none

## Levers

- `one-verdict` — `publish_refusals` decides for the pack and for each dependency; nothing re-derives it.
- `out-of-order-and-repeated` — two clones, clone against removal, clone against a pack being saved.
- `use-existing-apis` — `load_pack`, `_closure`, `_get_for_consultant_write` (was `_get_for_people_write`), `template_span`, `record_audit`.
- `failure-mode-visibility` — every reason is named, with the pack it belongs to.
- `implemented-not-invoked` — the copy is written by a route and read back by a route. No screen calls them yet, which is the owner's scope.
- `provenance-and-precedence` — the template version, licence and attribution are stored with the copy, because the template can change later.
- `grep-for-siblings` — engagement delete, and every table that names an engagement.
- `test-that-cannot-fail` — the column comparison asserts that it compared columns and rows.
- Build loop, from AgentSmith's `docs/build-loop-playbook.md` on `origin/main`: `split-by-measured-cost`
  (three API shards), `narrow-locally-broad-in-ci`, `rebuild-dont-add` (knowledge graph),
  `dont-redo-finished-work`, `debt-ratchet`.
