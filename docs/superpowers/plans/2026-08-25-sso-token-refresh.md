# SSO token refresh — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep SSO users signed in for the Keycloak SSO session by rotating httpOnly access + refresh cookies and `sessionStorage`, including idle RSC navigations.

**Architecture:** `POST /api/auth/token` sets `ots_access_token` and `ots_refresh_token`. `POST /api/auth/refresh` exchanges the refresh cookie. Client timer (~15s before `expiresAt`) and a single `apiFetch` 401 retry call refresh. Middleware refreshes when the access cookie is missing but refresh is present, forwards the new access on an internal request header so the same RSC render can send Bearer. FastAPI never receives the refresh cookie.

**Tech Stack:** Next.js App Router (Route Handlers, middleware Edge), existing PKCE/`sessionStorage`, Playwright `sso-required`, Keycloak `ots-web`.

**Spec:** `docs/superpowers/specs/2026-08-25-sso-token-refresh-design.md`

## Global Constraints

1. Lifetime: refresh until Keycloak SSO session dies. Not “same 5 min, synced.” Not realm access-TTL-only ops change.
2. Trigger: **Both:** client timer ~15s before `expiresAt`, **and** one `apiFetch` 401 → refresh → retry.
3. Store: Dual httpOnly cookies. `ots_access_token` (existing). **`ots_refresh_token`** (new). Client never reads the refresh token.
4. Refresh cookie Path: `/` (same as access). SameSite=Lax, HttpOnly, Secure in production.
5. `POST /api/auth/refresh` reads refresh cookie, proxies `grant_type=refresh_token` to Keycloak, `Set-Cookie` both tokens, JSON includes `access_token` + `expires_in`.
6. Token route also sets `ots_refresh_token` when Keycloak returns `refresh_token`. Refresh cookie `Max-Age` = `refresh_expires_in` (fallback 1800). Access cookie still `expires_in`.
7. Logout keepalive `POST /api/auth/logout` clears **both** cookies (`maxAge: 0`).
8. Refresh 400/401 → clear both cookies, `setAuthSession(null)`, no loop.
9. Middleware on document navigations: access cookie missing/empty and refresh present → refresh → Set-Cookie. FastAPI never sees the refresh cookie.
10. Scope `openid profile` unchanged. No `offline_access`. If Keycloak omits `refresh_token`, set `use.refresh.tokens=true` on `ots-web` in `infra/keycloak/ots-realm.json`.
11. Out of scope: workspace 401 empty-pane polish; list “couldn’t load”; opaque BFF; keycloak-js; dropping sessionStorage; PB-001; flipping `OTS_AUTH_MODE` default.
12. No new “auth mode” product UI. Keep sessionStorage access token. DRY cookie helpers. Stop+ask on conflict with PB-037 cookie contract (`ots_access_token` httpOnly SameSite=Lax Path=/).
13. Same-request RSC: middleware `Set-Cookie` is **not** visible to `cookies()` in the same render. Forward new access as request header `x-ots-refreshed-access` (see Task 6). `apiFetch` to FastAPI must **not** send that header.

**If a step would violate any rule → STOP and ask the human.**

---

## File map

| File | Role |
|------|------|
| `apps/web/lib/auth/auth-headers.ts` | `REFRESH_TOKEN_COOKIE`, `REFRESHED_ACCESS_HEADER` |
| `apps/web/lib/auth/token-cookies.ts` | `applyTokenCookies`, `clearTokenCookies`, `exchangeRefreshToken` |
| `apps/web/lib/auth/token-cookies.test.ts` | Unit tests for names, maxAge, header constant |
| `apps/web/lib/auth/session-from-tokens.ts` | `sessionFromTokenResponse` (shared by login + refresh) |
| `apps/web/app/api/auth/token/route.ts` | Apply both cookies |
| `apps/web/app/api/auth/logout/route.ts` | Clear both cookies |
| `apps/web/app/api/auth/refresh/route.ts` | Refresh grant |
| `apps/web/lib/auth/oidc.ts` | Use `sessionFromTokenResponse`; export nothing about refresh cookie |
| `apps/web/lib/auth/refresh-session.ts` | Client `refreshSession()` + in-flight lock |
| `apps/web/lib/context/role-context.tsx` | Timer |
| `apps/web/lib/api/backend.ts` | Client 401 → one refresh → retry |
| `apps/web/lib/auth/server-auth-headers.ts` | Cookie or `x-ots-refreshed-access` |
| `apps/web/middleware.ts` | Idle document refresh |
| `infra/keycloak/ots-realm.json` | `use.refresh.tokens` if needed |
| `apps/web/e2e/sso-required.spec.ts` | Refresh 200 after SSO |
| `docs/SPECS.md`, `docs/OPERATIONS.md`, `docs/manual-test-script.md`, backlog/archive | Docs |

**Do not create:** keycloak-js, second fetch client, auth-mode UI.

---

### Task 1: Cookie constants + apply/clear helpers + tests

**Files:**
- Modify: `apps/web/lib/auth/auth-headers.ts`
- Create: `apps/web/lib/auth/token-cookies.ts`
- Create: `apps/web/lib/auth/token-cookies.test.ts`
- Modify: `apps/web/lib/auth/auth-headers.test.ts` (add refresh cookie name assertion)

**Interfaces:**
- Produces:
  - `export const REFRESH_TOKEN_COOKIE = "ots_refresh_token"`
  - `export const REFRESHED_ACCESS_HEADER = "x-ots-refreshed-access"`
  - `export type OidcTokenJson = { access_token?: string; expires_in?: number; refresh_token?: string; refresh_expires_in?: number; id_token?: string }`
  - `export function applyTokenCookies(response: NextResponse, json: OidcTokenJson): void`
  - `export function clearTokenCookies(response: NextResponse): void`
- Consumes: `ACCESS_TOKEN_COOKIE`, `NextResponse` from `next/server`

- [ ] **Step 1: Write failing tests**

```typescript
// apps/web/lib/auth/token-cookies.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "./auth-headers";
import { applyTokenCookies, clearTokenCookies } from "./token-cookies";

test("refresh cookie name is ots_refresh_token", () => {
  assert.equal(REFRESH_TOKEN_COOKIE, "ots_refresh_token");
});

test("refreshed access header name", () => {
  assert.equal(REFRESHED_ACCESS_HEADER, "x-ots-refreshed-access");
});

test("applyTokenCookies sets access maxAge from expires_in and refresh from refresh_expires_in", () => {
  const response = new NextResponse(null, { status: 200 });
  applyTokenCookies(response, {
    access_token: "acc",
    expires_in: 300,
    refresh_token: "ref",
    refresh_expires_in: 1800,
  });
  const access = response.cookies.get(ACCESS_TOKEN_COOKIE);
  const refresh = response.cookies.get(REFRESH_TOKEN_COOKIE);
  assert.equal(access?.value, "acc");
  assert.equal(access?.maxAge, 300);
  assert.equal(refresh?.value, "ref");
  assert.equal(refresh?.maxAge, 1800);
});

test("applyTokenCookies refresh maxAge falls back to 1800", () => {
  const response = new NextResponse(null, { status: 200 });
  applyTokenCookies(response, {
    access_token: "acc",
    expires_in: 300,
    refresh_token: "ref",
  });
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.maxAge, 1800);
});

test("clearTokenCookies maxAge 0 both cookies", () => {
  const response = new NextResponse(null, { status: 204 });
  clearTokenCookies(response);
  assert.equal(response.cookies.get(ACCESS_TOKEN_COOKIE)?.maxAge, 0);
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.maxAge, 0);
});
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
cd apps/web && npm test
```

Expected: FAIL missing `REFRESH_TOKEN_COOKIE` / `./token-cookies`.

- [ ] **Step 3: Implement**

```typescript
// auth-headers.ts — add:
export const REFRESH_TOKEN_COOKIE = "ots_refresh_token";
export const REFRESHED_ACCESS_HEADER = "x-ots-refreshed-access";

export type OidcTokenJson = {
  access_token?: string;
  expires_in?: number;
  refresh_token?: string;
  refresh_expires_in?: number;
  id_token?: string;
};
```

```typescript
// token-cookies.ts
import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  type OidcTokenJson,
} from "@/lib/auth/auth-headers";

function cookieFlags(maxAge: number): {
  httpOnly: true;
  sameSite: "lax";
  path: "/";
  secure: boolean;
  maxAge: number;
} {
  return {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge,
  };
}

export function applyTokenCookies(
  response: NextResponse,
  json: OidcTokenJson,
): void {
  if (json.access_token) {
    response.cookies.set(
      ACCESS_TOKEN_COOKIE,
      json.access_token,
      cookieFlags(json.expires_in ?? 300),
    );
  }
  if (json.refresh_token) {
    response.cookies.set(
      REFRESH_TOKEN_COOKIE,
      json.refresh_token,
      cookieFlags(json.refresh_expires_in ?? 1800),
    );
  }
}

export function clearTokenCookies(response: NextResponse): void {
  response.cookies.set(ACCESS_TOKEN_COOKIE, "", cookieFlags(0));
  response.cookies.set(REFRESH_TOKEN_COOKIE, "", cookieFlags(0));
}
```

Put `OidcTokenJson` in `auth-headers.ts` as shown above.

- [ ] **Step 4: Re-run `cd apps/web && npm test` — expect PASS** (existing 7 + new tests).

- [ ] **Step 5: Commit**

```bash
git add apps/web/lib/auth/auth-headers.ts apps/web/lib/auth/auth-headers.test.ts apps/web/lib/auth/token-cookies.ts apps/web/lib/auth/token-cookies.test.ts
git commit -m "$(cat <<'EOF'
feat(auth): add refresh cookie helpers

EOF
)"
```

---

### Task 2: Token + logout routes use helpers; Keycloak refresh tokens

**Files:**
- Modify: `apps/web/app/api/auth/token/route.ts`
- Modify: `apps/web/app/api/auth/logout/route.ts`
- Modify: `infra/keycloak/ots-realm.json` (`ots-web` `attributes`)

**Interfaces:**
- Consumes: `applyTokenCookies`, `clearTokenCookies`
- Produces: login `Set-Cookie` includes refresh when Keycloak returns it

- [ ] **Step 1: Realm attribute**

On the `ots-web` client object, set:

```json
"attributes": {
  "pkce.code.challenge.method": "S256",
  "use.refresh.tokens": "true"
}
```

Keep existing `pkce.code.challenge.method`.

- [ ] **Step 2: Token route** — after `NextResponse` from Keycloak body, if `response.ok` parse JSON and `applyTokenCookies(next, json)` instead of inline `cookies.set` for access only.

- [ ] **Step 3: Logout route**

```typescript
import { NextResponse } from "next/server";
import { clearTokenCookies } from "@/lib/auth/token-cookies";

export async function POST(): Promise<NextResponse> {
  const next = new NextResponse(null, { status: 204 });
  clearTokenCookies(next);
  return next;
}
```

- [ ] **Step 4: `cd apps/web && npm test` — PASS**

- [ ] **Step 5: Commit**

```bash
git add apps/web/app/api/auth/token/route.ts apps/web/app/api/auth/logout/route.ts infra/keycloak/ots-realm.json
git commit -m "$(cat <<'EOF'
feat(auth): persist refresh token cookie on SSO login

EOF
)"
```

Note: local Keycloak must be recreated/imported for realm JSON to apply. Document in the commit body is enough; OPERATIONS one-liner is Task 8. If E2E later has no `refresh_token`, STOP and ask (realm not reloaded).

---

### Task 3: `exchangeRefreshToken` + `POST /api/auth/refresh`

**Files:**
- Modify: `apps/web/lib/auth/token-cookies.ts` (add `exchangeRefreshToken`)
- Create: `apps/web/app/api/auth/refresh/route.ts`

**Interfaces:**
- Consumes: `applyTokenCookies`, `clearTokenCookies`, `REFRESH_TOKEN_COOKIE`
- Produces:
  - `export async function exchangeRefreshToken(refreshToken: string): Promise<{ ok: boolean; status: number; json: OidcTokenJson; text: string }>`
  - `POST /api/auth/refresh` → 200 + cookies + JSON on success; 401 + `clearTokenCookies` if no cookie or Keycloak rejects

- [ ] **Step 1: Implement `exchangeRefreshToken`** (same ISSUER as token route: `process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER ?? "http://localhost:8081/realms/ots"`; client id `process.env.NEXT_PUBLIC_OTS_OIDC_CLIENT_ID ?? "ots-web"`):

```typescript
export async function exchangeRefreshToken(
  refreshToken: string,
): Promise<{
  ok: boolean;
  status: number;
  json: OidcTokenJson;
  text: string;
}> {
  const issuer =
    process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER ??
    "http://localhost:8081/realms/ots";
  const clientId =
    process.env.NEXT_PUBLIC_OTS_OIDC_CLIENT_ID ?? "ots-web";
  const response = await fetch(`${issuer}/protocol/openid-connect/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "refresh_token",
      client_id: clientId,
      refresh_token: refreshToken,
    }),
  });
  const text = await response.text();
  let json: OidcTokenJson = {};
  try {
    json = JSON.parse(text) as OidcTokenJson;
  } catch {
    json = {};
  }
  return { ok: response.ok, status: response.status, json, text };
}
```

- [ ] **Step 2: Refresh route**

```typescript
import { NextRequest, NextResponse } from "next/server";
import { REFRESH_TOKEN_COOKIE } from "@/lib/auth/auth-headers";
import {
  applyTokenCookies,
  clearTokenCookies,
  exchangeRefreshToken,
} from "@/lib/auth/token-cookies";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const refreshToken = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!refreshToken) {
    const next = NextResponse.json(
      { error: "missing_refresh_token" },
      { status: 401 },
    );
    clearTokenCookies(next);
    return next;
  }
  const result = await exchangeRefreshToken(refreshToken);
  const next = new NextResponse(result.text, {
    status: result.status,
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (result.ok) {
    applyTokenCookies(next, result.json);
  } else {
    clearTokenCookies(next);
  }
  return next;
}
```

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/auth/token-cookies.ts apps/web/app/api/auth/refresh/route.ts
git commit -m "$(cat <<'EOF'
feat(auth): add POST /api/auth/refresh

EOF
)"
```

---

### Task 4: `sessionFromTokenResponse` + client `refreshSession` + timer

**Files:**
- Create: `apps/web/lib/auth/session-from-tokens.ts`
- Modify: `apps/web/lib/auth/oidc.ts` (`completeLogin` uses it)
- Create: `apps/web/lib/auth/refresh-session.ts`
- Modify: `apps/web/lib/context/role-context.tsx`

**Interfaces:**
- Produces:
  - `export function sessionFromTokenResponse(tokens: { access_token: string; id_token?: string; expires_in: number }): AuthSession` — same role/name/sub/`expiresAt` math as current `completeLogin` (`expires_in - 30`)
  - `export async function refreshSession(): Promise<AuthSession | null>` — `POST /api/auth/refresh`; on ok `setAuthSession(sessionFromTokenResponse(...))`; on fail `setAuthSession(null)`; **single in-flight Promise** so timer and 401 retry share one call
- Consumes: `setAuthSession`, `AuthSession`

- [ ] **Step 1: Move JWT decode + session build from `completeLogin` into `sessionFromTokenResponse`. `completeLogin` still fetches `/api/auth/token` then `setAuthSession(sessionFromTokenResponse(tokens))`. Keep `id_token` on session when present (logout still needs it). On refresh, Keycloak may return a new `id_token`; use it if present, else keep previous `getAuthSession()?.idToken` when rebuilding.

Refresh JSON may omit `id_token`. Signature:

```typescript
export function sessionFromTokenResponse(
  tokens: {
    access_token: string;
    id_token?: string;
    expires_in: number;
  },
  previous?: AuthSession | null,
): AuthSession
```

`idToken: tokens.id_token ?? previous?.idToken`.

- [ ] **Step 2: `refreshSession`**

```typescript
let inFlight: Promise<AuthSession | null> | null = null;

export async function refreshSession(): Promise<AuthSession | null> {
  if (inFlight) {
    return inFlight;
  }
  inFlight = (async () => {
    try {
      const response = await fetch("/api/auth/refresh", { method: "POST" });
      if (!response.ok) {
        setAuthSession(null);
        return null;
      }
      const tokens = (await response.json()) as {
        access_token: string;
        id_token?: string;
        expires_in: number;
      };
      if (!tokens.access_token || !tokens.expires_in) {
        setAuthSession(null);
        return null;
      }
      const session = sessionFromTokenResponse(tokens, getAuthSession());
      setAuthSession(session);
      return session;
    } catch {
      setAuthSession(null);
      return null;
    } finally {
      inFlight = null;
    }
  })();
  return inFlight;
}
```

Assign `inFlight = null` in `finally` **after** the promise body completes (the sketch above clears too early if `finally` runs before waiters — keep `inFlight` until the inner async finishes; set `inFlight = null` at the end of the inner try/finally of the async IIFE only).

- [ ] **Step 3: RoleProvider timer** — when `session` is non-null, `setTimeout` for `Math.max(session.expiresAt - Date.now() - 15_000, 0)` then `refreshSession()` and `setSession` with the result (or `null`). Clear timeout on unmount / session change. Do not overlap timers.

- [ ] **Step 4: `cd apps/web && npm test` — PASS**

- [ ] **Step 5: Commit**

```bash
git add apps/web/lib/auth/session-from-tokens.ts apps/web/lib/auth/oidc.ts apps/web/lib/auth/refresh-session.ts apps/web/lib/context/role-context.tsx
git commit -m "$(cat <<'EOF'
feat(auth): refresh session before access token expiry

EOF
)"
```

---

### Task 5: `apiFetch` / `apiDownload` one 401 refresh retry (client only)

**Files:**
- Modify: `apps/web/lib/api/backend.ts`

**Interfaces:**
- Consumes: `refreshSession` from `@/lib/auth/refresh-session`
- Produces: same `apiFetch` / `apiDownload` signatures

- [ ] **Step 1:** After a **client** (`typeof window !== "undefined"`) `BackendApiError` with `status === 401`, call `refreshSession()` once; if it returns a session, **retry the original fetch once** with new `authHeaders()`. If refresh returns null, throw the original 401. **Do not** refresh-retry on the server path. **Do not** retry more than once. **Do not** send `x-ots-refreshed-access` to FastAPI.

Extract an internal `async function send(path, init)` used by both `apiFetch` and `apiDownload` for the retry, or duplicate the 401 branch in both functions (prefer one `withClientRefreshRetry` helper in `backend.ts` — do not create a second HTTP client).

- [ ] **Step 2: Commit**

```bash
git add apps/web/lib/api/backend.ts
git commit -m "$(cat <<'EOF'
feat(auth): retry API 401 once after token refresh

EOF
)"
```

---

### Task 6: Middleware + `serverAuthHeaders` same-request header

**Files:**
- Create: `apps/web/middleware.ts`
- Modify: `apps/web/lib/auth/server-auth-headers.ts`

**Interfaces:**
- Consumes: `ACCESS_TOKEN_COOKIE`, `REFRESH_TOKEN_COOKIE`, `REFRESHED_ACCESS_HEADER`, `exchangeRefreshToken`, `applyTokenCookies`
- Produces: middleware `config.matcher` skips `_next/static`, `_next/image`, `favicon.ico`, `api/auth`

- [ ] **Step 1: `serverAuthHeaders`**

```typescript
export async function serverAuthHeaders(): Promise<Record<string, string>> {
  const { cookies, headers } = await import("next/headers");
  const token =
    (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value ||
    (await headers()).get(REFRESHED_ACCESS_HEADER) ||
    undefined;
  return headersFromCookieToken(token);
}
```

- [ ] **Step 2: Middleware** — if method is GET/HEAD (document), skip if pathname starts with `/api/auth`. If access cookie present, `NextResponse.next()`. If no refresh cookie, `NextResponse.next()`. Else `exchangeRefreshToken(refresh)`; if not ok, `NextResponse.next()` (do not loop). If ok, `const next = NextResponse.next({ request: { headers: requestHeaders } })` where `requestHeaders` is a copy of `request.headers` with `REFRESHED_ACCESS_HEADER` set to the new `access_token`; `applyTokenCookies(next, result.json)`; return `next`.

Edge: `token-cookies.ts` importing `NextResponse` is fine. Do **not** import `next/headers` in middleware.

```typescript
export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
```

Inside middleware, `if (request.nextUrl.pathname.startsWith("/api/auth")) return NextResponse.next();`

- [ ] **Step 3: Commit**

```bash
git add apps/web/middleware.ts apps/web/lib/auth/server-auth-headers.ts
git commit -m "$(cat <<'EOF'
feat(auth): refresh access cookie on idle RSC navigations

EOF
)"
```

---

### Task 7: `sso-required` E2E for refresh

**Files:**
- Modify: `apps/web/e2e/sso-required.spec.ts`

**Interfaces:**
- Consumes: `loginViaKeycloak`, `isKeycloakUp`

- [ ] **Step 1: Add test**

```typescript
test("after SSO, POST /api/auth/refresh returns 200", async ({ page }) => {
  test.skip(!keycloakAvailable, "Keycloak not running on :8081");
  await loginViaKeycloak(page, {
    username: "alex",
    password: "alex",
    expectHeaderName: /Alex Morgan/i,
  });
  const refreshResponse = await page.request.post("/api/auth/refresh");
  expect(refreshResponse.status()).toBe(200);
  const body = (await refreshResponse.json()) as { access_token?: string };
  expect(body.access_token).toBeTruthy();
  await expect(page.getByText(/Alex Morgan/i)).toBeVisible();
});
```

`page.request` is same origin as the page (`:3101`) so it sends cookies.

- [ ] **Step 2: Run**

```bash
cd apps/web && npx playwright test --project=sso-required
cd apps/web && npx playwright test --project=chromium e2e/sso-login.spec.ts
```

Expected: previous tests + new one pass. If refresh 401, realm likely stale — reload Keycloak from `ots-realm.json`, do not fake 200. If Playwright dirties `apps/web/tsconfig.json`: `git checkout -- apps/web/tsconfig.json`.

- [ ] **Step 3: Commit**

```bash
git add apps/web/e2e/sso-required.spec.ts
git commit -m "$(cat <<'EOF'
test(e2e): required-mode token refresh after SSO

EOF
)"
```

---

### Task 8: Docs + archive PB-038

**Files:**
- Modify: `docs/SPECS.md` §3.1
- Modify: `docs/OPERATIONS.md` (SSO subsection — Keycloak import needed for `use.refresh.tokens`; refresh keeps SSO past access TTL)
- Modify: `docs/manual-test-script.md` one line
- Modify: `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`
- Modify: spec done-when checkboxes

- [ ] **Step 1: SPECS** — after the cookie sentence, add: refresh uses httpOnly `ots_refresh_token`; `POST /api/auth/refresh` + middleware keep RSC Bearer until Keycloak SSO ends.

- [ ] **Step 2: Archive PB-038 dated 2026-08-25** with spec path, cookie names, E2E. Suggested next **PB-001**.

- [ ] **Step 3: DRY**

```bash
rg -n "ots_refresh_token" apps/web
```

Expected: product code uses `REFRESH_TOKEN_COOKIE` only (tests/docs may name the string).

- [ ] **Step 4: Commit**

```bash
git add docs/SPECS.md docs/OPERATIONS.md docs/manual-test-script.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md docs/superpowers/specs/2026-08-25-sso-token-refresh-design.md
git commit -m "$(cat <<'EOF'
docs: archive PB-038 SSO token refresh

EOF
)"
```

---

## Spec coverage self-review

| Spec item | Task |
|-----------|------|
| Refresh cookie on login | 2 |
| POST /api/auth/refresh | 3 |
| Timer | 4 |
| 401 retry | 5 |
| Middleware + same-request header | 6 |
| Logout both cookies | 2 |
| E2E | 7 |
| Docs + archive | 8 |
| No offline_access / realm attribute | 2 |
| Client never reads refresh token | 3–5 (cookie httpOnly) |

## Placeholder scan

None.

## Type consistency

`OidcTokenJson`, `applyTokenCookies`, `clearTokenCookies`, `exchangeRefreshToken`, `refreshSession`, `sessionFromTokenResponse`, `REFRESH_TOKEN_COOKIE`, `REFRESHED_ACCESS_HEADER` used with those names in every later task.
