# Required-mode UI reads — no mock fallback — Design Spec

**Date:** 2026-08-25  
**Status:** Approved (design locked; awaiting plan)  
**Backlog:** PB-037 (Required-mode UI reads should fail auth cleanly, not fall back to in-memory mocks on 401)  
**Builds on:** `OTS_AUTH_MODE=required` (`services/api/audit.py` `get_actor`); Playwright project `sso-required` (`:3101` → `:8001`); `withApiFallback` (401/403 rethrow); `lib/services/engagement-service.ts` catch-all mock; sessionStorage SSO (`lib/auth/session.ts`); `SPECS.md` §3.1  
**Coding gates:** DRY shared helpers; no new “auth mode” product toggle; optional `:8000` demo headers stay; stop+ask on conflict with existing SSO journey.

---

## Goal

On **required-mode** UI (`:3101` / `:8001`), unauthenticated **reads** must feel like normal auth failure: **Sign in with SSO**, **no mock engagement cards**. After SSO, reads hit the real API with Bearer. Default optional suite (`:3100` → `:8000`) still uses client demo `X-OTS-User-*` when logged out.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Unauth UX | Centered empty state: “Sign in to see engagements” + **Sign in with SSO** (reuses `beginLogin`). Header SSO remains. **Not** “No engagements yet”. **Not** ghost/skeleton cards. |
| Mock on 401/403 | Never. All remaining `lib/services/*` catch-all `catch { mock }` go through `withApiFallback`. |
| RSC / server `apiFetch` | No demo `X-OTS-User-*`. Bearer from **httpOnly cookie** only. |
| Client `apiFetch` | Unchanged dual identity: sessionStorage Bearer if signed in; else demo headers (optional `:8000`). |
| Cookie | Set on existing `POST /api/auth/token` success (`Set-Cookie`). Name `ots_access_token`. `HttpOnly`, `SameSite=Lax`, `Path=/`. `Secure` only in production. `Max-Age` from `expires_in`. Clear on logout and expired session. Cookie is **Next-origin only** — browser does not send it to FastAPI `:8001`; RSC copies it into `Authorization`. |
| Session storage | Keep `sessionStorage` for client. Dual store. Not cookie-only. Not opaque BFF. |
| Default auth | No `.env` / compose flip to `required`. |
| Out of scope | Opaque BFF session; dropping sessionStorage; requiring Bearer on optional `:8000`; new auth-mode UI; Keycloak users; PB-001 creds |

---

## Architecture

```text
Browser client (:3101)
  sessionStorage Bearer  →  fetch :8001  (Authorization)
  logged out             →  fetch :8001  (X-OTS-User-* demo)   // optional API accepts; required API 401s

Next RSC / Route Handlers
  cookies().ots_access_token  →  apiFetch :8001  (Authorization only)
  no cookie                   →  no demo headers → required API 401

POST /api/auth/token (existing PKCE exchange)
  JSON tokens to browser  +  Set-Cookie ots_access_token
```

**UI unit:** `EngagementList` distinguishes `authRequired` vs empty list. Centered prompt calls existing `beginLogin` (same Keycloak path as header).

**Service unit:** `withApiFallback` is the only mock gate. `engagement-service`, `teleology-service`, `stream-service`, `review-service`, leftover `process-service` catch-alls, and any similar swallow-all must use it. `lib/api/*` stays mock-free.

---

## Error handling

- `BackendApiError` 401/403: rethrow; UI shows centered SSO prompt (engagements) or existing error chrome elsewhere — **never** mock snapshot.
- Network / 5xx / status 0: still mock fallback (UI-only offline). Do not treat 401 as offline.
- Logout (`logout()`): `setAuthSession(null)` **and** clear cookie (small route or `Set-Cookie` max-age 0).

---

## Tests

- **Unit:** `authHeaders()` / server helper omits demo identity when `window` is undefined and no cookie. `engagementService.list()` on 401 does not return mock snapshot.
- **E2E (`sso-required`):** unauthenticated `/engagements` on `:3101` — no mock cards; centered **Sign in with SSO** visible. After `loginViaKeycloak` (alex) — real API list (or empty real list, not fixture names). Default `chromium` `sso-login` unchanged.
- Skip if Keycloak down (existing pattern).

---

## Docs / backlog

- `SPECS.md` §3.1: 401/403 never mock; cookie for RSC Bearer; optional client demo headers unchanged.
- `OPERATIONS.md` / `manual-test-script.md`: one line if auth E2E matrix lists unauth required-mode UI.
- Archive **PB-037** with date + evidence when done.

---

## Done when

- [ ] Catch-all mock fallbacks no longer swallow 401/403
- [ ] RSC/server fetches send no demo headers; cookie Bearer after SSO
- [ ] Centered SSO empty state on unauth required-mode engagements
- [ ] `sso-required` E2E covers unauth read + post-SSO real data
- [ ] Default optional E2E still green; no default auth flip
- [ ] PB-037 archived

---

## Spec self-review

- No placeholders. Cookie vs sessionStorage split is explicit (cross-origin API cannot use the Next cookie).
- Empty state A locked; not confused with “no engagements yet”.
- Slice is one auth-read path; optional mode demo headers stay client-only.
