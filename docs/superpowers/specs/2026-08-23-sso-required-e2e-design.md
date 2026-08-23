# SSO-required mode E2E — Design Spec

**Date:** 2026-08-23  
**Status:** Approved (design locked; awaiting plan)  
**Backlog:** PB-034 (SSO-required mode E2E — `OTS_AUTH_MODE=required`)  
**Builds on:** `services/api/auth.py` (off / optional / required); `apps/web/e2e/sso-login.spec.ts`; Playwright `webServer` API on :8000; Keycloak `ots-web` password-grant; OPERATIONS §5.4 / manual-test §6.2  
**Coding gates (this slice + ongoing):** DRY / shared helpers first; no redundant files; parameterized reuse; scope/auth consistency; docs↔product sync; backlog archive; **UI stays intuitive on the consultant/stakeholder journey** (product-shippable).

---

## Goal

Prove staging-like **`OTS_AUTH_MODE=required`** automatically: tokenless mutations fail; authenticated consultant (alex) succeeds via API Bearer **and** via SSO UI → one real mutation — without breaking the default optional E2E suite.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Scope | **Both** — (A) API-only 401/200 + (B) full UI SSO + mutation under required |
| Default suite | Unchanged: optional/default API on **:8000** |
| Required API | Second Playwright webServer on **:8001** with `OTS_AUTH_MODE=required` + `OTS_OIDC_ISSUER=http://localhost:8081/realms/ots` |
| Isolation | Dedicated Playwright **project** (e.g. `sso-required`) so other specs never hit :8001 by accident |
| Token for A | Keycloak **password-grant** (`ots-web`, alex/alex) — same as manual-test script |
| Mutation under test | One cheap authenticated mutating call already used in docs (e.g. stream approval PATCH) — prefer existing endpoint, no new API |
| UI path (B) | Reuse Keycloak login chrome from `sso-login`; then one journey-clear mutation (consultant does a normal workshop/engagement write that already exists) — **no new UI chrome** for “required mode” |
| Skip | If Keycloak unavailable — same `beforeAll` skip pattern as `sso-login` |
| Default auth in compose / `.env` | **Unchanged** (stay optional for day-to-day) |
| Out of scope | New Keycloak users; flipping all E2E to required; fixing G8/G11 leftovers; multi-tenant auth |

---

## Architecture

```text
Playwright default project  → web :3100 + API :8000 (optional / current)
Playwright sso-required     → web :3100 (or reuse) + API :8001 (required)
                                    ↑
                              OTS_OIDC_ISSUER + OTS_AUTH_MODE=required
```

**Web API base for B:** point the required-project web (or test hooks) at `http://localhost:8001` via the same env mechanism the app already uses for API URL — do **not** invent a second client stack. Prefer one shared helper for “fetch Keycloak password token” used by API tests (and any UI helper that needs a Bearer outside PKCE).

**DRY:** Extract `getKeycloakPasswordToken({ username, password })` (or equivalent) once under `apps/web/e2e/` helpers; reuse for API cases. Do not duplicate login fill logic if a small `loginViaKeycloak(page, user)` helper can serve both `sso-login` and required UI without bloating — only if it reduces lines cleanly.

---

## Tests (done shape)

### A — API-only (`e2e/sso-required-api.spec.ts` or section in `sso-required.spec.ts`)

1. Tokenless mutating request to :8001 → **401** + `WWW-Authenticate` (or existing API shape).  
2. Bearer alex → same mutation → **200** (or success body).

### B — Full UI

1. Skip if Keycloak down.  
2. Sign in as alex via SSO (journey matches existing Sign in with SSO).  
3. Perform one existing consultant mutation against required API.  
4. Assert success in UI (no auth-error toast / page stuck); optionally assert network 200 on the mutation.

---

## Docs / backlog

- OPERATIONS §6.1: list `sso-required` among Playwright specs; note :8001 required server for that project only.  
- `manual-test-script.md` §6.2: mark strict-mode 401 covered by automated E2E (keep curl snippet as optional manual).  
- SPECS: one line if auth E2E matrix is documented there.  
- Archive **PB-034** with date + evidence (spec path + e2e files + project name).

---

## Product / UI journey note

Required mode must not add confusing “auth mode” UI. Consultant journey stays: **Sign in with SSO → work as today**. Failures without login should feel like normal auth failure (401), not a broken offline mock.

---

## Done when

- [ ] Playwright project runs A + B against :8001 required API  
- [ ] Default E2E on :8000 still green without required  
- [ ] Shared token/login helpers — no duplicated grant/login blobs  
- [ ] Docs + PB-034 archived  
- [ ] No default `.env` / compose flip to required  

---

## Spec self-review

- Both A+B locked; dual-port isolation avoids suite breakage.  
- DRY helpers called out.  
- UI: reuse SSO journey, no new product chrome.  
- Out of scope keeps slice small.
