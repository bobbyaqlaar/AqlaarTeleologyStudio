# Review — pb-100-pack-publish-gate

Design: `.agent-rfc/designs/pb-100-pack-publish-gate.md`

**Files:** `services/templates/model.py`, `services/templates/pack_file.py`, `services/templates/publish_gate.py`, `services/templates/importers/apqc.py`, `services/api/db_models.py`, `services/api/template_store.py`, `services/api/engagements_router.py`, `services/api/migrations/versions/p100a1b2c3d4_pack_publish_facts.py`, `services/api/tests/test_pack_clone.py`, `services/api/tests/test_template_import_apqc.py`

## Pass 1 — findings: 0

- `declared-vs-enforced` — OK. `POST /api/v1/engagements/{id}/packs/{pack_id}/clone` calls `clone_pack_into_engagement` before any write. That function reads `status`, `licence_verified_at`, and `mapping_draft`. The importer sets `mapping_draft` from `AGENT-GENERATED DRAFT` in the mapping file and does not set a verification time or `published`.
- `implemented-not-invoked` — OK. The clone route is the entry a member consultant hits. `auto_load_templates` still only marks a baseline loaded. `save_pack` still stores a draft. Neither copies a pack into an engagement.
- `ambiguous-signals` — OK. A licence note, including one that says to verify the terms, is still `licence is not verified`. A blank verification time is the same refusal. 409 lists every reason. 404 is a missing pack, and a non-member is `Engagement not found`. 501 `Pack clone is not built` is a pack that passed and was not copied.
- `guards-must-be-able-to-fail` — OK. Draft status, a missing verification, and a draft mapping each refuse on their own. A pack with all three returns all three reasons. The clear-pack path raises `CloneNotBuilt` and the route does not catch that and write.

The copy into an engagement is not built. A pack that passes the gate stays where it is. Telecom stays `draft`, with no `licence_verified_at`, and `mapping_draft` true. There is no screen that records a verification or publishes a pack.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one function, called by the clone route
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] checked — no screen; the API refusal is the control
Group 6 · Signal integrity            [x] checked — 409, 404, and 501 are different outcomes
Group 7 · Auth & session integrity    [x] checked — member consultant; a stakeholder is 403; an outsider is 404
```

Gates run: `pytest services/api/tests` (213 passed). `ruff check` on the touched Python passed. No web files changed.

## Pass 2 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`. The sign-off above is for this design's own work and is not repeated.

The clone route and `publish_refusals` are untouched. The "document pack" of PB-105 is a PDF, not a template pack, and does not read or publish one.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
