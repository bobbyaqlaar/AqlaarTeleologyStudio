---
status: active
scope:
  - apps/web/lib/engagement/engagement-error-kind.ts
  - apps/web/lib/engagement/engagement-error-kind.test.ts
  - apps/web/lib/engagement/require-engagement.ts
  - apps/web/app/engagements/[id]/error.tsx
  - apps/web/app/engagements/[id]/page.tsx
  - apps/web/app/engagements/[id]/alignment/page.tsx
  - apps/web/app/engagements/[id]/audit/page.tsx
  - apps/web/app/engagements/[id]/connectors/page.tsx
  - apps/web/app/engagements/[id]/initiatives/page.tsx
  - apps/web/app/engagements/[id]/reality/page.tsx
  - apps/web/app/engagements/[id]/review/page.tsx
  - apps/web/app/engagements/[id]/settings/page.tsx
  - apps/web/app/engagements/[id]/streams/page.tsx
  - apps/web/app/engagements/[id]/teleology/page.tsx
  - apps/web/app/engagements/[id]/workshop/page.tsx
  - apps/web/app/engagements/[id]/streams/[streamId]/page.tsx
  - apps/web/app/engagements/[id]/streams/[streamId]/ontology/page.tsx
  - apps/web/app/engagements/[id]/streams/[streamId]/process/page.tsx
---
# Missing, denied, and failed are different screens

## Problem

`engagementService.get` throws on 404, so `if (!engagement) notFound()` never runs. An unknown id shows "Could not load engagement" and "Try again when the service is up", with no way back. A 403 is shown as sign-in. The stream detail page calls `notFound()` when the stream exists but its baseline is not loaded. The process page does not.

## Approach

- 404 calls `notFound()`. That screen already says the resource does not exist and links back to engagements. The API uses that same 404 when the actor is not a participant, so a guessed id is not confirmed. This slice does not split that 404.
- 403 on the engagement error screen says "You cannot see this" and links back. It does not ask for sign-in and does not offer an outage retry. 401 stays sign-in. Any other failure stays "Could not load engagement" with retry.
- A stream that is on the engagement but has no baseline stays on the stream page and says the baseline is not loaded. A stream that is not on the engagement is still not found.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package.
- P3 gap — PB-103. No new span.
- P4 applies — The kind tests cover 404, 403, 401, and 500. The stream test covers missing, unloaded, and ready.
- P7 applies — No `any`. The error screen stays a client component.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — The membership 404 is not relabelled as denied.
- P14 n/a — No fixture re-pin.
- P15 applies — Missing, denied, auth, and failed are four named kinds. An unloaded baseline is not "does not exist".
- P16 applies — A missing id goes to the not-found page. A denied or failed load does not call `notFound()`.

## Deviations

none

## Dependencies

none

## Levers

- `denied-vs-missing` — 404 is not found, 403 is not allowed, and a failed load is the only one that asks for a retry. An unloaded baseline is not a missing stream.
