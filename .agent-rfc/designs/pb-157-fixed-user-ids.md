---
status: active
scope:
  - infra/keycloak/ots-realm.json
  - services/api/tests/test_realm_user_ids.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/OPERATIONS.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-157 — the demo users keep their ids when the Keycloak container is recreated

## Problem

A participant record, a `people` row and an audit event hold the token's `sub`, which is Keycloak's
user id. The dev container has no volume, so a recreated one imports `ots-realm.json` again, and the
file gives no ids: Keycloak makes up new ones. Everyone is then off their engagements, and the picker
lists each person twice. It has already happened: the local audit log holds three ids for Alex Morgan
(`81dcfc50…` from 2026-07-10, `e444f052…` and `e8a3d01e…` on 2026-12-27).

## Approach

1. **Each user in the realm file has an `id`.** Keycloak's import keeps it, so `sub` is the same in
   every container made from the file.
2. **The ids are the ones in use now** on the owner's machine (`e8a3d01e…` for alex, `3dbfbfcb…` for
   jordan), so records made with them stay valid and nothing is migrated.
3. **A test pins them.** A realm user with no id, a repeated id, or a changed one fails it.

**Not a volume**, the row's other option. A stored realm ignores later changes to the file (the import
skips a realm that exists), which is how PB-151 met a container without the audience mapper; and
`down -v` would still lose the ids. A person added by hand in the admin console is still lost with
the container; `docs/OPERATIONS.md` says to add them to the file, with an id.

**Not here:** the plaintext demo passwords (PB-121), and records under ids from earlier containers.
No engagement on this machine has a participant under one. The running container is not recreated.

## Pillars

- P1 applies — scope above; design before code.
- P2 applies — two lines in one file. No volume, package, route or migration.
- P3 n/a — no runtime path changes.
- P4 applies — a test on the file, red first and mutated; and real Keycloak containers, before and after.
- P7 applies — the ids are config, in the config file; none is in code but the test that pins them.
- P8 n/a — no telemetry contract change.
- P9 n/a — no worker.
- P10 n/a — no model call.
- P11 n/a — no input from outside is read.
- P12 applies — a user id is not a secret: it is in every token and record. No credential is added or moved.
- P13 applies — nothing is weakened.
- P14 applies — knowledge graph rebuilt. No other baseline holds these.
- P15 applies — the test names the user and says what changing an id breaks.
- P16 applies — recreating the container is the recovery path, and it now brings the same people back.

## Deviations

none

## Dependencies

none

## Levers

- `verify-on-the-real-thing` — the claim is about Keycloak's import, so it is measured on Keycloak 26.0, not read from its docs.
- `docs-match-behaviour` — two guides tell people to recreate the container; both say what that keeps and loses.
- Build loop: `rebuild-dont-add` (knowledge graph).
