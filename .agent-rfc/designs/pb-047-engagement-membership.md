---
status: active
scope:
  - services/api/membership.py
  - services/api/engagements_router.py
  - services/api/export_router.py
  - services/api/process_router.py
  - services/api/gaps_router.py
  - services/api/comments_router.py
  - services/api/teleology_router.py
  - services/api/audit.py
  - services/api/connectors_router.py
  - services/api/agents_router.py
  - services/api/alignment_router.py
  - services/api/reality_router.py
  - services/api/solutions_router.py
  - services/api/ontology_router.py
  - services/api/process_model_router.py
  - services/api/db.py
  - services/api/tests/test_membership.py
  - services/api/tests/test_agents_bpmn_edit_endpoints.py
  - services/api/tests/test_sso_role.py
---
# Limit each engagement to the people on its participant record

## Problem

`list_engagements` returns every row. `get_engagement` and the other engagement routes do not check who is asking. Create used to stamp "Alex Morgan" on the new row; it now stores the caller, and nothing else can add a person. A second user who knows the id can open the engagement, its audit trail, and its PDF. PB-048 will read function-unit scope from this same record. This slice does not read `X-OTS-Function-Units` as scope, and it does not give the administrator role a bypass. That is PB-080.

## Approach

- A participant counts when `participants[].userId` equals `actor.id`. A missing row and a row the actor is not on both return 404 with `Engagement not found`. The list omits the others. It does not return an empty list for a user who has engagements.
- One dependency on every engagement router reads the path param `engagement_id`, the query `engagementId`, and a JSON body's `engagementId`. No id means the route is not an engagement route. Two different ids is 400. The actor is resolved only after an id is present, so a missing bearer in required mode stays 401.
- Routes that address a child row by its own id (`comment` resolve, process-model actor delete, method delete) load that row and apply the same userId check. A miss and a foreign engagement use the child resource's existing 404.
- A consultant who is already a participant may add or replace a participant (`consultant` or `stakeholder` only) and remove one, but not the last one. `functionUnits` is stored and not enforced. Create still records the caller and does not invent a name.
- Fresh seed rows use the demo header ids `user-consultant` and `user-stakeholder`. A database that already has the old seed ids is not rewritten.
- `POST /api/v1/agents/run-due` stays behind its cron secret. It is not a per-engagement user route.
- The BPMN-edit unit tests point that gate at their fake session, and the fake engagement includes `user-consultant`. The audience test patches the `auth` module object `decode_bearer` actually uses, so a later fixture that unloads `auth` cannot make the check hit a live JWKS.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. FastAPI dependencies and the JSONB column already exist.
- P3 gap — PB-103. No new span.
- P4 applies — `test_membership.py`.
- P7 applies — Pydantic V2 request model for the participant write. Route handlers stay async where they already were.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker. The cron route is unchanged.
- P10 n/a — No LLM route.
- P11 n/a — Membership uses the actor the existing auth function already built. The body is read only for an engagement id.
- P12 applies — No secret. The cron secret check is untouched.
- P13 applies — The gate is on the routers, including the copies the tests mount. A non-member is 404, not a successful empty read of that engagement.
- P14 n/a — No golden fixture re-pin.
- P15 applies — List omission is "not a participant". 404 is "this id is not yours or does not exist". Those are different responses. An empty participant list is not treated as public.
- P16 applies — The dependency raises. Callers do not catch it and continue. Removing the last participant is 409, and the previous record stays.

## Deviations

none

## Dependencies

none

## Levers

- `consistent-auth-gates` — The same userId check sits on every engagement router, plus the child-id routes the path param does not name.
- `declared-vs-enforced` — The participant record is what list, get, and the other engagement routes read.
- `ambiguous-signals` — A non-member and a missing engagement share 404. The list does not use that 404, and it does not use an empty list to mean "the check did not run".
- `guards-must-be-able-to-fail` — An actor id that is not on the record fails the request. Administrator is not a bypass.
