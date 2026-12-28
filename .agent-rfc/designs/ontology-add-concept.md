---
status: active
scope:
  - services/api/ontology_router.py
  - services/api/fuseki_client.py
  - services/api/models.py
  - services/api/solutions_router.py
  - services/api/tests/test_ontology_add_class.py
  - services/api/tests/test_ontology_shacl.py
  - services/ingest/shacl_validate.py
  - services/ingest/shapes.ttl
  - services/ingest/tests/test_shacl_validate.py
  - apps/web/components/ontology/**
  - apps/web/lib/ontology/**
  - apps/web/lib/api/ontology-service.ts
  - apps/web/lib/api/ontology-service.test.ts
  - apps/web/e2e/ontology-add-concept.spec.ts
  - docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md
  - docs/PRODUCT_BACKLOG.md
  - docs/BURNDOWN.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# S16 — a consultant adds a business concept to the data model

Plan: `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` § S16.
Finding: F3 in `docs/UI_REVIEW_2026-12-04.md`.

## Problem

Measured on 2026-12-28, on `8e17820`, through the API and a live Fuseki:

- A custom process starts with one concept, "Business concept". `POST …/classes`
  answers 405 and `PATCH` on an unknown URI 404, so it can never get a second.
- **"Save concept" has never worked.** `FusekiClient.update_class` sends
  `DELETE … INSERT DATA … WHERE`, which is not SPARQL. Every save answers 400.
  The line dates from the first commit; the one test mocks the method. So the seed
  concept cannot be renamed either, and an added one could not be corrected.
- With Fuseki down the API answers a bare 500 without CORS headers, because
  `httpx` errors are not `FusekiError`.
- The owner picker offers the engagement's own functions (`custom-…`); the shapes
  accept only the 11 standard ones, so picking one is always refused.
- "Not assigned" is sent as "unchanged", so an owner cannot be taken off.
- The banner says "…as you grow the model", which the screen could not do.
- No concept name is shared: 0 duplicates inside the 65 templates, and 0 between
  the processes of any of the 13 industries.
- Fuseki's dataset is in memory (`ja:DatasetTxnMem`). A restart erases every
  concept, link and mapping.

**The owner's decisions, 2026-12-28, in a question dialog:**

1. Include the repair of Save concept. Removing a concept is its own backlog row.
2. A name that exists is **refused, in any process of the engagement**, with the
   reason; the consultant can add the process as a prefix or suffix. (The owner
   asked for an instance of one name with two meanings; the report gives one.)
3. The engagement's own functions are accepted, in add, save and validate.
4. Moving the data model to disk is a separate slice, next; this one states the limit.

Who may add: consultants, as S16's title says. A stakeholder is refused (403).

## Approach

1. **`POST /ontology/{eng}/{stream}/classes`** with a name and an optional owning
   function. The stream goes through `validate_stream_or_custom`, the concept
   through `build_class_candidate_graph` and the shapes (422 with violations). The
   server makes the URI, `ots:Concept_<uuid>`.
2. **One rule for names**, in the write itself: the insert (or rename) carries
   `FILTER NOT EXISTS` over the graphs of the engagement's usable processes, so two
   people adding the same name at once cannot both succeed. Then the row is read
   back; if it is not there, 409 names the process that has it. Names compare
   without case or extra spaces. A save that keeps the name is never refused.
   A usable process whose graph is empty is filled first, as opening it does;
   otherwise its names would read as "free" when they were never looked at.
   Usable = loaded or custom, and switched on (`solutions_router`, made public).
3. **Shapes.** `load_shapes(extra_function_units)` extends the allowed list for one
   check. A name must contain a visible character and be at most 200 long (longest
   template name: 105). Each rule gets a sentence a consultant can read.
4. **`update_class`** becomes one valid update that replaces name and owner.
5. **Transport errors** in `FusekiClient` become `FusekiError` 503.
6. **`_iri`** refuses a value that could leave its brackets, for class and concept URIs
   alike. Both come from the client, and the repaired update makes them live.
7. **Screen.** "Add business concept" at the top of the Details tab, for consultants. A
   small form: name, owning function, Add, Cancel. The answer stands under the
   button. Created: green, and the new concept is selected. Refused by the rules:
   amber with the violations beside it. Name taken: amber, naming the process.
   Unavailable: red, and the text stays. "Save concept" answers the same way.
8. **Unsaved edits.** The concept editor's text moves up to the workspace, so a
   refresh or a tab change no longer drops it. Selecting another concept, adding,
   validating and leaving save first; when that fails nothing else happens and the
   screen says why. "Discard changes" is the way out. Leaving uses `useSaveOnLeave`.
9. **Banner.** "Custom process — add business concepts here", saying where, for a
   consultant; a stakeholder reads that a consultant adds them.

**What this accepts.** A template loaded after a name was typed is not compared with
it. An added concept has no lines on the graph until it is linked. A process
switched off is not compared.

**Not here:** removing a concept and the in-memory store (both filed as rows); audit
events for data-model writes (PB-081 owns audit coverage).

## Pillars

- P1 applies — owner-decided; this record precedes the code.
- P2 applies — reuses the SHACL path, `validate_stream_or_custom`, `allowed_function_units`, `_usable_streams`, `useSaveOnLeave`, `StatusBanner`, `ShaclViolationsPanel`; no package. Graph impact is in the review.
- P3 gap — PB-103: no span per route in this router.
- P4 applies — API, ingest, unit and browser tests; red first; every new assertion mutated and restored.
- P7 applies — Pydantic V2 request model; async handlers with DB reads in `asyncio.to_thread`; no `any`; client components.
- P8 gap — PB-103.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 applies — the typed name is data: escaped into SPARQL, rendered as text; the URI is made by the server.
- P12 n/a — no credential.
- P13 applies — the function list widens only to the engagement's own directory, on the owner's decision; an unknown function is still refused, and name rules get stricter.
- P14 applies — the knowledge graph is rebuilt; the enum-sync test keeps pinning the 11 in `shapes.ttl`.
- P15 applies — created, refused by the rules, name taken and unavailable are four different answers; an unread process is filled before its names count as free.
- P16 applies — a failed add or save keeps the text and runs nothing after it; when the read-back fails the screen says "may not have been", not "was not".

## Deviations

none

## Dependencies

none

## Levers

- `use-existing-apis` — one SHACL path, extended, not a second.
- `validate-on-the-receiving-side` — names, functions and URIs are checked by the API.
- `consistent-auth-gates` — the consultant check, behind the membership gate.
- `out-of-order-and-repeated` — the name check is inside the write.
- `failure-is-not-a-result` — unavailable is not rejected, and neither is created.
- `test-the-contract` — asserted through the routes against a live Fuseki, and in a browser after a reload.
- `declared-vs-enforced` — the banner promises only what the screen does.
