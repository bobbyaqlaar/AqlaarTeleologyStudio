# SSO access-token refresh — Design Spec

**Date:** 2026-08-25  
**Status:** Approved (design locked; awaiting plan)  
**Backlog:** PB-038 (SSO session lasts Keycloak SSO lifetime, not a single ~5 min access token)  
**Builds on:** PB-037 dual store (`ots_access_token` httpOnly + `sessionStorage`); `POST /api/auth/token`; `POST /api/auth/logout`; Playwright `sso-required`; public PKCE client `ots-web`  
**Coding gates:** DRY shared cookie helpers; no new “auth mode” UI; no opaque BFF; keep sessionStorage access token; stop+ask on conflict with PB-037 cookie contract.

---

## Goal

A signed-in user stays signed in for the **Keycloak SSO session** (idle window, typically ~30 min), not only the ~5 min access-token TTL. `sessionStorage` and the httpOnly access cookie stay in lockstep. RSC deep links after idle still get a Bearer. Default optional auth and demo headers are unchanged.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Lifetime | Refresh until Keycloak SSO session dies. Not “same 5 min, synced.” Not realm access-TTL-only ops change. |
| Trigger | **Both:** client timer ~15s before `expiresAt`, **and** one `apiFetch` 401 → refresh → retry. |
| Store | Dual httpOnly cookies. `ots_access_token` (existing). **`ots_refresh_token`** (new). Client never reads the refresh token. |
| Refresh cookie Path | `/` (same as access). SameSite=Lax, HttpOnly, Secure in production. Path `/api/auth` would hide the cookie from middleware on `/engagements` navigations. |
| Refresh route | `POST /api/auth/refresh` — reads refresh cookie, proxies `grant_type=refresh_token` to Keycloak (same issuer proxy as token route), `Set-Cookie` both tokens, JSON body includes `access_token` + `expires_in` for `sessionStorage`. |
| Token route | Existing `POST /api/auth/token` also sets `ots_refresh_token` when Keycloak returns `refresh_token`. `Max-Age` for refresh cookie = `refresh_expires_in` (fallback 1800). Access cookie still `expires_in`. |
| Logout | Existing keepalive `POST /api/auth/logout` clears **both** cookies (`maxAge: 0`). |
| Refresh failure | 400/401 from Keycloak → clear both cookies, `setAuthSession(null)`, do not loop. User signs in with SSO again. |
| RSC idle | Next.js **middleware**: on document navigations, if access cookie missing/empty and refresh cookie present, call the same refresh logic, `Set-Cookie`, continue. FastAPI never sees the refresh cookie. |
| Scope | `openid profile` unchanged. No `offline_access` (refresh dies with SSO session, not a forever offline token). If Keycloak omits `refresh_token` for `ots-web`, set client attribute `use.refresh.tokens=true` in `infra/keycloak/ots-realm.json`. |
| Out of scope | Workspace 401 empty-pane polish; list “couldn’t load” vs empty; opaque BFF; keycloak-js; dropping sessionStorage; PB-001; flipping `OTS_AUTH_MODE` default |

---

## Architecture

```text
Login (PKCE) → POST /api/auth/token
  JSON access → sessionStorage
  Set-Cookie ots_access_token (maxAge=expires_in)
  Set-Cookie ots_refresh_token (maxAge=refresh_expires_in)

While tab open
  timer (~15s before expiresAt) → POST /api/auth/refresh
  apiFetch 401 → POST /api/auth/refresh once → retry original

Idle deep link (RSC)
  middleware: no access cookie, has refresh → refresh → Set-Cookie → RSC Bearer

Logout
  POST /api/auth/logout (keepalive) clears both cookies
  sessionStorage cleared
```

**Units:**
- `REFRESH_TOKEN_COOKIE = "ots_refresh_token"` next to `ACCESS_TOKEN_COOKIE` in `auth-headers.ts`
- Shared server helper to apply both cookies on a `NextResponse` (token + refresh + logout)
- `POST /api/auth/refresh` route
- Client `refreshSession()` used by timer and `apiFetch`
- Middleware file `apps/web/middleware.ts` (new) — document requests only, skip `/api/auth/*` to avoid recursion

---

## Error handling

- Unauthenticated required-mode list: `apiFetch` 401 with no refresh cookie → refresh POST fails → original 401 → existing SSO empty state. One extra refresh attempt is OK.
- Refresh success: update `AuthSession.accessToken` and `expiresAt` (`expires_in - 30` seconds, same as `completeLogin`).
- No retry storm: at most one refresh per failed `apiFetch`. Timer does not stack overlapping refresh calls (single in-flight lock).

---

## Tests

- **Unit:** cookie name constant; applying refresh `Set-Cookie` uses `refresh_expires_in`.
- **E2E `sso-required`:** after `loginViaKeycloak`, `POST /api/auth/refresh` returns 200; header still signed in; no 5-minute wait. Skip if Keycloak down.
- Default `chromium` `sso-login` still passes.

---

## Docs / backlog

- `SPECS.md` §3.1: access + refresh httpOnly cookies; refresh keeps SSO until Keycloak session ends.
- `OPERATIONS.md` / manual-test: one line — stay signed in across access TTL via refresh.
- Open **PB-038** in `PRODUCT_BACKLOG.md`; archive when done.

---

## Done when

- [x] Refresh cookie set on login token exchange
- [x] `POST /api/auth/refresh` rotates both cookies + sessionStorage access
- [x] Client timer and single 401 retry both call it
- [x] Middleware refreshes access for idle RSC navigations
- [x] Logout clears both cookies
- [x] `sso-required` covers refresh 200 after SSO
- [x] Docs + PB-038 archived
