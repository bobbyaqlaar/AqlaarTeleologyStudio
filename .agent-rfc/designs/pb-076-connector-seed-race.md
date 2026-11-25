---
status: active
scope:
  - services/api/connectors_router.py
  - services/api/tests/test_connectors_first_visit.py
---
# Losing the race to seed connector rows is not a failed load

## Problem

The connectors page opens with `Promise.all([listConnections, listMappings])` (`apps/web/components/connectors/connectors-workspace.tsx:83`). Both GETs call `_ensure_state`, which reads the engagement's `ConnectorConnectionRow`s, returns if any exist, and otherwise inserts one row per connector type plus the default mappings and commits.

On a first visit there are no rows, so both requests read empty and both insert. `ConnectorConnectionRow` is keyed on `(engagement_id, connector_type)`, so the second commit raises `IntegrityError`. Nothing catches it: the request becomes an unhandled 500, and because that response never passes through the CORS middleware the browser reports status 0, which the web turns into "Couldn't load this workspace". A reload works, because by then the winner's rows exist and both requests take the early return. This is R-29 in `docs/PRODUCT_BACKLOG.md`.

## Approach

- The seed becomes idempotent instead of exclusive. `_ensure_state` keeps its read, and when the commit raises `IntegrityError` it rolls back, reads again, and returns if the rows are now there. Losing the race is then a normal outcome: the loser serves the winner's rows.
- If the rows are still absent after the rollback, the `IntegrityError` is re-raised. A real constraint failure stays a failure and is not reported as a seeded workspace.
- The row check moves into `_has_state(session, engagement_id)`. One named check, used before the insert and again after a rollback, and a seam a test can hold open to put a request on the losing side of the race deterministically.
- No lock, no `ON CONFLICT`: the recovery is dialect-agnostic, and it covers two worker processes as well as two requests in one.
- The engagement 404 keeps its place ahead of the seed, so an unknown id is still not found rather than seeded.
- The six `_ensure_state` callers are untouched; all of them get the tolerance.
- Out of scope, recorded in the review: the check reads connection rows only, so an engagement whose mappings were all deleted would have the default mappings re-seeded on the next GET. That is not this finding, and no mapping-delete endpoint exists today.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. `IntegrityError` comes from the SQLAlchemy already in `requirements.txt`.
- P3 gap — PB-103. No new span. The connectors router emits none today and this slice does not add the first.
- P4 applies — `test_connectors_first_visit.py` runs against a real Postgres database, as the other router tests do: a first visit seeds once, a second call is a no-op, a request put on the losing side of the race still returns the winner's rows and does not duplicate mappings, and an `IntegrityError` with no rows behind it still raises.
- P7 applies — Sync SQLModel session and `with get_session()`, matching the rest of the router. Full type hints, no new dataclass model, no direct provider SDK call.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document. The seeded values are the repository's own defaults.
- P12 applies — No secret. Connector credentials are untouched; `DEFAULT_INSTANCE_URLS` are the existing non-secret defaults.
- P13 applies — No gate or test weakened. The recovery is narrowed to `IntegrityError` and still requires the rows to exist before it returns.
- P14 n/a — No fixture re-pin.
- P15 applies — A lost seed race and a failed load are different outcomes. The loser returns 200 with the seeded state; it does not report a workspace that could not be loaded, and a genuine integrity failure is not relabelled as success.
- P16 applies — The recovery path is reading the winner's rows in the same request, so the user no longer has to reload.

## Deviations

none

## Dependencies

none

## Levers

- `out-of-order-and-repeated` — Two requests that arrive together, in either order, both end with one seeded set of rows. The second does not fail and does not write a duplicate.
- `failure-mode-visibility` — The only outcome that still raises is an integrity failure with no rows behind it, which is a real fault rather than a race the server can absorb.
