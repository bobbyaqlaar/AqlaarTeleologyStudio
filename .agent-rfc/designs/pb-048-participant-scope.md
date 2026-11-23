---
status: active
scope:
  - services/api/audit.py
  - services/api/membership.py
  - services/api/tests/test_membership.py
  - services/api/tests/test_agents_bpmn_edit_endpoints.py
  - apps/web/lib/auth/session.ts
  - apps/web/lib/context/role-context.tsx
  - apps/web/lib/auth/scoped-edit.ts
  - apps/web/components/shell/participant-scope.tsx
  - apps/web/app/engagements/[id]/layout.tsx
  - apps/web/components/review/review-queue-table.tsx
  - apps/web/components/teleology/teleology-workspace.tsx
---
# Read function-unit scope from the participant, not the browser header

## Problem

`get_actor` copies `X-OTS-Function-Units` onto the actor after the token or demo identity is known. A stakeholder can send a wider list than the engagement allows. The web client defaults that list to finance and operations and sends it on every call. Nothing in the UI writes a different list. PB-047 stores `functionUnits` on the participant and does not read it. The IdP still proves identity and the coarse role only.

## Approach

- `get_actor` no longer reads the header. Its function units come from a context value the engagement gate sets after the membership check: the matching participant's `functionUnits`, or an empty list when the request names no engagement. An empty list is not a grant.
- The gate still runs before the route actor is built, because `get_actor` depends on it. A missing bearer in required mode is still 401. A non-member is still 404. Consultant edit rights do not use this list.
- The client stops sending the header. The role context starts empty. On an engagement page, a client component loads that engagement and sets the scope from the participant whose `userId` is the signed-in subject or the demo actor id. A failed load sets an empty list.
- Custom function ids on the participant are strings. The client scope list is `string` so those ids are not dropped. The engagement's own function catalog is unchanged.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. `contextvars` is in the standard library.
- P3 gap — PB-103. No new span.
- P4 applies — `test_membership.py` covers the header losing to the record. The web suite covers the session helper.
- P7 applies — No new API model. The client scope type widens from the standard-library union to `string`.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker. The cron actor is still built without this header.
- P10 n/a — No LLM route.
- P11 applies — The header is untrusted. It is not copied onto the actor. The record was written by a consultant participant.
- P12 applies — No secret.
- P13 applies — The old default finance/operations is not left in place as a silent grant.
- P14 n/a — No golden fixture re-pin.
- P15 applies — Empty scope means this actor has no function units on this engagement. It does not mean the check was skipped. Consultant edit-all is a different flag.
- P16 applies — The gate raises before the route runs. A failed engagement load on the client clears the scope instead of keeping the previous engagement's units.

## Deviations

none

## Dependencies

none

## Levers

- `untrusted-headers-are-not-a-session` — `X-OTS-Function-Units` is not the actor's scope.
- `channel-precedence` — The participant record wins over the header. The IdP role is still the coarse role.
- `ambiguous-signals` — An empty unit list is "no units granted". Consultant edit-all does not look like a populated list.
- `declared-vs-enforced` — `functionUnits` stored by PB-047 is what the edit check reads.
