---
status: active
scope:
  - services/api/ontology_router.py
  - services/api/fuseki_client.py
  - services/api/models.py
  - services/api/tests/test_ontology_add_class.py
  - apps/web/components/ontology/**
  - apps/web/lib/ontology/**
  - apps/web/lib/api/ontology-service.ts
  - apps/web/lib/api/ontology-service.test.ts
  - apps/web/lib/types/index.ts
  - apps/web/e2e/ontology-add-concept.spec.ts
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-156 — a consultant removes a business concept

## Problem

A concept can be added and renamed (plan S16) but never removed, so a mistake stays in the
data model. Read in the code on `47a641b`:

- **a.** `ontology_router` has no route that removes a class.
- **b. More things point at a concept than its own triples.** Step, goal and thesaurus links
  and the promoted seed are in the process's graph. A process variable
  (`process_globals.concept_uri`), a method parameter (`method_params.concept_uri`) and a
  connector field (`connector_field_mappings`, type `owl_class`) are in Postgres.
- **c. A link can outlive its target.** A step can leave the process, and the Links tab lists
  such a link as text, with no Unlink. If it counted as use, the concept could never be removed.
- **d. A link can arrive after a removal.** `set_link`, `set_goal_link`, `set_concept_mapping`
  and `promote_seed` insert without looking at the class. `set_link` also takes the step from
  the concept that had it first.

## Owner's decision, 2026-12-28

Refuse while anything links to it, and show what does. Only concepts a consultant added, not
template ones.

## Approach

1. **`POST /ontology/{eng}/{stream}/classes/remove`** with `{uri}`, 204. Consultants only, as
   for adding. The name follows `goal-links/remove` and `concept-mapping/remove`.
2. **Which concepts.** `create_class` is the only writer of `…/ontology/Concept_<uuid>`, so that
   prefix says who made it, also for concepts added before this change. The server gives the
   verdict as `addedByConsultant`; the screen does not read the URI. The first concept of a
   custom process came with the process and stays. 409 otherwise.
3. **What counts as a link.** Every triple about the concept except its type, name and owner,
   and every triple that names it, so a new kind of link refuses by default. Then the three
   Postgres places in (b), for this engagement and the shared catalogue. A connector field is
   typed by hand, so both the full URI and the `ots:` form the list shows are matched.
4. **A link whose target is gone is not use.** A step id that is nowhere in the process, and a
   goal row that is not in this process, go with the concept.
5. **409 says what**, grouped, by the names the screen uses, and which action takes it off.
6. **The check is in the write too.** The delete carries `FILTER NOT EXISTS` over the links,
   except the dead ones it was told of. The concept is read back; if it is there, 409.
7. **Links need the class.** The four writes in (d) insert only where the class exists, each in
   one update, so a link that arrives late writes nothing and the route answers 404.
8. **Screen.** "Remove concept" beside Save, for a consultant on a concept that was added. A
   dialog names it and says it cannot be undone. The answer stands under the form, where it
   stays readable while the links are taken off. Removed: green, and the first concept is
   selected. In use: amber, with the list. Unavailable: red, and it may or may not be gone.
   Already removed by someone else: said, and the list is refreshed.

**What this accepts.** Postgres and Fuseki share no transaction: a variable or connector field
given this type between the check and the write keeps a type that is gone. An AI solution option
that mentions the concept does not block: it keeps the name as text, and an accepted one cannot
be dismissed on screen, so it would block for good.

**Not here:** removing template concepts; audit events for data-model writes (PB-081, as in
S16); an Unlink button for a step that is gone.

## Pillars

- P1 applies — owner-decided; this record precedes the code.
- P2 applies — one route, one query and one guarded update beside the existing ones; the existing Dialog, answer view and failure text. No package, table or migration.
- P3 gap — PB-103: no span per route in this router.
- P4 applies — API tests against a live Fuseki and Postgres, web unit tests, a browser spec; red first; every new assertion mutated.
- P7 applies — Pydantic V2 request; async handler, database reads in `asyncio.to_thread`; no `any`; client components.
- P8 gap — PB-103.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 applies — the URI passes `_iri` before SPARQL, dead ids are escaped, and names are shown as text.
- P12 n/a — no credential.
- P13 applies — nothing is weakened: no baseline, budget or existing assertion is loosened. The service's method count goes from 16 to 17 because a method is added.
- P14 applies — the knowledge graph is rebuilt; a test holds that no template uses the added-concept prefix.
- P15 applies — removed, in use, came with the process, already gone and unavailable are five different answers.
- P16 applies — if the store does not answer, nothing is claimed; if the refresh after "already removed" fails, the answer still shows.

## Deviations

none

## Dependencies

none

## Levers

- `irreversible-needs-confirmation` — the dialog says so before it runs.
- `out-of-order-and-repeated` — the check is in the write, a late link writes nothing, a second removal is 404.
- `one-verdict` — the server says which concepts can be removed.
- `grep-for-siblings` — every store that holds a concept URI was looked for, not only the graph.
- `failure-is-not-a-result` — unavailable is not refused, and neither is removed.
- `test-the-contract` — asserted through the routes and read back, and in a browser after a reload.
- Build loop, from AgentSmith's `docs/build-loop-playbook.md` on `origin/main`: `split-by-measured-cost`
  (API shards), `narrow-locally-broad-in-ci` (one broad local run, since CI is blocked),
  `rebuild-dont-add` (knowledge graph), `dont-redo-finished-work`, `debt-ratchet`.
