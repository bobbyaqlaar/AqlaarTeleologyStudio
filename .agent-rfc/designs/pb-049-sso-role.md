---
status: active
scope:
  - services/api/auth.py
  - services/api/audit.py
  - services/api/tests/test_sso_role.py
  - apps/web/lib/auth/session-from-tokens.ts
  - apps/web/lib/auth/session-from-tokens.test.ts
  - apps/web/lib/types/index.ts
  - apps/web/lib/auth/session.ts
  - infra/keycloak/ots-realm.json
---
# Refuse an SSO token that has no OTS role, and check its audience

## Problem

`claims_to_identity` returns `consultant` when the token has no `stakeholder` realm role. A realm user with only `default-roles-ots` becomes a consultant. `decode_bearer` sets `verify_aud` false, so a token minted for another client in the realm is accepted. The web session builder repeats the same default. The Keycloak realm defines `consultant` and `stakeholder` and does not put `ots-web` on the access token audience. PB-080 still owns what an administrator may edit. This slice only names the role and refuses to invent it.

## Approach

- Realm roles that count are `administrator`, `stakeholder`, and `consultant`, in that order. Any other role list, including an empty one, raises 401 from `claims_to_identity`. The demo header channel is unchanged.
- `decode_bearer` verifies the audience `OTS_OIDC_AUDIENCE`, default `ots-web`. An empty variable still uses `ots-web`.
- `sessionFromTokenResponse` uses the same order and throws when none of the three roles is present, so login does not store a consultant session.
- The realm gains an `administrator` role and an access-token audience mapper for `ots-web`. No user is given that role. The demo role switcher does not offer it.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. PyJWT already verifies audience.
- P3 gap — PB-103. No new span.
- P4 applies — `test_sso_role.py` and `session-from-tokens.test.ts`.
- P7 applies — No new API model. `UserRole` gains `administrator`.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — The token is verified before its claims are read as a role.
- P12 applies — No secret. The realm file still holds the local demo passwords it already had.
- P13 applies — A missing OTS role is 401. It is not `consultant`. Audience verification stays on when the env var is empty.
- P14 n/a — No golden fixture re-pin.
- P15 applies — `administrator` is not the fallback, and a missing role is not reported as `consultant`.
- P16 applies — `claims_to_identity` raises `HTTPException` 401. `get_actor` does not catch that exception, so the request fails instead of continuing as a demo actor.

## Deviations

none

## Dependencies

none

## Levers

- `guards-must-be-able-to-fail` — No OTS role is 401. Another client's audience fails `jwt.decode`.
- `channel-precedence` — A bearer token still wins over `X-OTS-User-*`. The header channel is the demo path and is not this default.
- `ambiguous-signals` — Missing role and `consultant` are different results. `administrator` is not produced by the fallback.
