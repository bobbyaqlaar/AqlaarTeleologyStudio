---
status: active
scope:
  - apps/web/next.config.ts
  - apps/web/tsconfig.json
  - apps/web/package.json
  - apps/web/.gitignore
  - apps/web/eslint.config.mjs
  - apps/web/playwright.config.ts
  - apps/web/playwright.production.config.ts
  - apps/web/config/endpoints.json
  - apps/web/app/engagements/[id]/**
  - apps/web/components/engagements/**
  - apps/web/lib/engagement/**
  - apps/web/lib/config/**
  - apps/web/lib/testing/**
  - apps/web/lib/named-state-cards.test.ts
  - apps/web/e2e/production-errors.spec.ts
  - apps/web/e2e/sso-required.spec.ts
  - docs/**
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-152 — a signed-out deep link says the app is broken

## Problem

Measured 2026-12-27 on production builds of `2c17ef7`. `requireEngagement` runs
in a server component and lets the API's 401 reach `app/engagements/[id]/error.tsx`.
In production Next.js replaces a server error with a plain `Error`, so the
boundary cannot tell what happened (`engagement-error-kind.ts`, KNOWN LIMIT):

| API | HTTP | Screen |
|---|---|---|
| 401, 403, 503, not running | 500 | "This screen failed to render", only **Try again** |
| 404 | 404 | the not-found page (correct) |

A signed-out visitor has no way to sign in, and an outage is reported as "The
error is in the app, not the service". The dev server redacts nothing, so
`sso-required` cannot see any of it.

`requireEngagement` is the only server-side API call in the 14 pages that use
it, so there is no second gap of this kind behind it.

## Approach

**Decide on the server.** `requireEngagement` sorts the failure while it still
has the real error:

| Kind | Does | HTTP |
|---|---|---|
| 401 | `unauthorized()` → `unauthorized.tsx` | 401 |
| 403 | `forbidden()` → `forbidden.tsx` | 403 |
| 404 | `notFound()`, unchanged | 404 |
| other status, or unreachable | rethrows the error with a fixed `digest`, which Next.js does pass on | 500 |

- **`experimental.authInterrupts`** is what makes the first two work. The owner
  approved it on 2026-12-27. The alternatives, measured on the same build:
  returning a result for pages to render sends **200** for everything, an outage
  included; a middleware rewrite sends every status but needs its own API call
  for each page view.
- **An outage stays 500, not 503.** A page has no supported way to choose 503.
  500 is still a server fault to monitoring, which is what it is.
- **"Try again" must ask again.** `reset()` re-renders without fetching
  (`error.md`), so after a server-side failure it can only repeat it. For a
  failed load the button refreshes the route and then resets. The render-crash
  screen keeps `reset()`, as its text says.
- The screens are the existing ones. The "You cannot see this" frame moves to a
  component, because two files show it now.

**Tests on a production build.** `playwright.production.config.ts` builds into
its own `.next-production` and starts it (`npm run test:e2e:production`). It is separate so it needs no
database, Fuseki or Keycloak, and the main suite does not pay for a build. The
spec runs its own fake API on a configured port, and closes it to be
unreachable. A 200 with no `valueStreams` gives a real render crash.
`sso-required`'s deep-link test, on the real API, now checks for HTTP 401 too.

## Pillars

- P1 applies — this record, before the edits; scope above.
- P2 applies — Next's own interrupts and digest, existing state components; no package.
- P3 n/a — no new route, job or model call.
- P4 applies — the spec is run against the old code first; each new assertion is mutation-checked.
- P7 applies — no `any`; `error.tsx` and the shared frame's users keep `use client` where they have handlers.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model.
- P11 n/a — the API's error text is not shown; only the kind is.
- P12 n/a — the fake API takes no credential.
- P13 applies — no check is loosened; the lint-ignore and budget tests are widened to the new config.
- P14 applies — the knowledge graph fixture is rebuilt.
- P15 applies — signed out, no access, outage and our own crash are four screens; before, one screen meant all four.
- P16 applies — if the retry fails again the same screen comes back, still naming the service.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — the failure only exists on a production build, so the test uses one.
- `denied-vs-missing` — 401, 403 and 404 are told apart in the status as well as on screen.
- `failure-mode-visibility` — a signed-out visit no longer counts as a server fault; an outage still does.
- `ambiguous-signals` — "failed to render" means a render crash only.
