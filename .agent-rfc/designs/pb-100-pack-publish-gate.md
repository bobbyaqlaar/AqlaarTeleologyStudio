---
status: active
scope:
  - services/templates/model.py
  - services/templates/pack_file.py
  - services/templates/publish_gate.py
  - services/templates/importers/apqc.py
  - services/api/db_models.py
  - services/api/template_store.py
  - services/api/engagements_router.py
  - services/api/migrations/versions/p100a1b2c3d4_pack_publish_facts.py
  - services/api/tests/test_pack_clone.py
  - services/api/tests/test_template_import_apqc.py
---
# Refuse an unpublished pack before it is copied into an engagement

## Problem

Packs are stored as `draft`. Their `licence` text says to verify the source terms before publishing. Telecom's stream mapping file is marked `AGENT-GENERATED DRAFT`. Nothing that would copy a pack into an engagement reads those facts. S7, the clone, is not built. The clone must refuse first, and a clear pack must not be reported as copied.

## Approach

- Two new facts, both defaulting so that today's packs stay unpublished. `licence_verified_at` is empty until a person records a verification. `mapping_draft` is true only when the mapping file that built the pack contains `AGENT-GENERATED DRAFT`. The importer sets that flag and does not set a verification time or `published`.
- `publish_refusals` returns every reason that applies: status is not `published`, licence verification is missing, mapping is still a draft. A licence note is not a verification. One reason does not hide another.
- `clone_pack_into_engagement` raises `PackNotPublishable` with those reasons and does not take a database session, so it cannot write. When no reason remains it raises `CloneNotBuilt` and still does not write.
- `POST /api/v1/engagements/{id}/packs/{pack_id}/clone` is the clone entry. A member consultant reaches it. A missing pack is 404. Refusals are 409 with the reason list. A pack that passes is 501 `Pack clone is not built`. The pack row is not updated.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. Alembic adds two columns.
- P3 gap — PB-103. No new span.
- P4 applies — `test_pack_clone.py` and the telecom import assertion.
- P7 applies — No new response model. The 409 detail is a list of reasons. Route handlers stay async.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — The pack row is data the store already accepted. The gate reads it. It does not treat the licence sentence as an instruction.
- P12 applies — No secret.
- P13 applies — Draft, unverified, and draft-mapping stay refusals. The importer does not flip them.
- P14 n/a — No golden fixture re-pin. Default values are omitted from the pack JSON, so an unchanged pack keeps its hash.
- P15 applies — 409 lists the reasons. 404 is a missing pack. 501 is a pack that passed and was not copied. None of those is success.
- P16 applies — The clone function raises before a write. The route does not catch that and continue into a copy.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — Status, licence verification, and the draft-mapping flag are what the clone entry reads.
- `implemented-not-invoked` — The clone route is the entry, and it calls the gate before any write.
- `ambiguous-signals` — A licence note is not a recorded verification. 501 is not a copied pack.
- `guards-must-be-able-to-fail` — Each of the three facts can refuse on its own.
