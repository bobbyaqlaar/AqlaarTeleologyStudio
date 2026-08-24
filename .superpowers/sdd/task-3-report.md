# Task 3 Report: UI journey B under required API

**Status:** DONE_WITH_CONCERNS  
**Branch:** `feat/pb-034-sso-required-e2e`  
**Date:** 2026-08-24

## What I implemented

Added one new Playwright test in `apps/web/e2e/sso-required.spec.ts`:

- `SSO UI: alex signs in and mutation succeeds against required API`

Flow stays pure UI:

1. Sign in through Keycloak as consultant `alex`
2. Confirm return to `REQUIRED_WEB`
3. Use existing engagement-dashboard create flow
4. Wait for browser `POST ${REQUIRED_API}/api/v1/engagements`
5. Assert response is OK and request carries `Authorization: Bearer ...`
6. Assert streams page lands successfully with O2C card visible

No new product UI, no auth-mode chrome, no `.env` / compose / `:8000` changes.

## Chosen UI mutation + selector path

Chosen mutation: create engagement from dashboard via existing consultant flow.

Selector path:
`"New engagement" -> "#engagement-name" / "#engagement-client" / "#engagement-industry" -> "Create and open streams"`

Why chosen:

- Lightest existing UI mutation found in current journey
- Works for consultant `alex`
- No LLM dependency
- Visible success state already exists on streams page

## Tests + results

RED target:

```bash
cd apps/web && npx playwright test e2e/sso-required.spec.ts --project=sso-required --grep "SSO UI: alex signs in and mutation succeeds against required API"
```

Result:

- `FAIL`
- Timed out after `300000ms`
- Expected reason: test waited for engagement-create mutation before UI mutation steps existed

GREEN target:

```bash
cd apps/web && npx playwright test e2e/sso-required.spec.ts --project=sso-required --grep "SSO UI: alex signs in and mutation succeeds against required API"
```

Result:

- `PASS`
- `1 passed (20.5s)`

Full required project:

```bash
cd apps/web && npx playwright test --project=sso-required
```

Result:

- `3 passed (20.6s)`
- Existing API tests still green
- New UI journey green

## TDD Evidence (RED then GREEN)

RED:

- Wrote skeletal UI SSO test first
- Verified it failed for correct reason: no create-engagement UI mutation was performed, so `page.waitForResponse()` timed out

GREEN:

- Added only existing UI steps needed to perform engagement creation
- Re-ran focused test and saw pass
- Re-ran full `sso-required` project and saw all pass

## Files changed

- `apps/web/e2e/sso-required.spec.ts`
- `.superpowers/sdd/task-3-report.md`

Also reverted generated drift after Playwright:

- `apps/web/tsconfig.json` restored with `git checkout -- apps/web/tsconfig.json`

## Self-review / concerns

Checks:

- Reused existing helpers: `loginViaKeycloak`, `isKeycloakUp`, `REQUIRED_API`, `REQUIRED_WEB`
- Matched existing Keycloak skip pattern
- Stayed inside existing UI journey
- No duplicate helpers introduced
- No docs/task-4 edits made

Concerns:

- Required code-index DB sync could not run because `pgvector` extension is unavailable in both local `cursor_code_db` and project Postgres (`CREATE EXTENSION vector` failed)
- UI test creates an engagement and does not delete it; this matches current local e2e pattern and did not block verification

================ SYSTEM DATABASE UPDATE LOGS ================
State Change Registered : MODIFIED
Target Workspace File : apps/web/e2e/sso-required.spec.ts
Checksum Hash Tracker : 7b87b302bfcb176fa909d30410ad6faec74fc1d2d1ce58af6bca3c9a1d5b9f24
Structural Nodes Synced : 0 Functions / 0 Classes / 0 Docs Sections
Note : Sync blocked because pgvector extension missing in available PostgreSQL instances
==============================================================
