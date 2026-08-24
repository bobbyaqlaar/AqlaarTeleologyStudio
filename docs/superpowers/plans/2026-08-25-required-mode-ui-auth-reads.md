# Required-mode UI auth reads — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Required-mode UI reads (`:3101` → `:8001`) never fall back to mock data on 401/403; unauthenticated engagements show a centered Sign in with SSO prompt; after SSO, RSC can send Bearer via an httpOnly cookie.

**Architecture:** Dual session: keep `sessionStorage` for the browser; set `ots_access_token` httpOnly cookie on `POST /api/auth/token`. Client `apiFetch` still uses sessionStorage Bearer or demo `X-OTS-User-*`. Server `apiFetch` uses cookie Bearer only (no demo headers). All `lib/services/*` mock catch-alls go through `withApiFallback`. `EngagementList` shows empty-state A on 401/403.

**Tech Stack:** Next.js App Router (`cookies()`, Route Handlers), existing `withApiFallback`, Playwright project `sso-required`, FastAPI `OTS_AUTH_MODE=required`.

**Spec:** `docs/superpowers/specs/2026-08-25-required-mode-ui-auth-reads-design.md`

## Global Constraints

1. No redundant code, files, or docs at slice end.
2. No copy-paste functions — shared library.
3. Before new function: search existing helpers; reuse/extend.
4. Prefer one parameterized helper over near-duplicates.
5. Clean dead imports / unused exports / obsolete docs when finishing.
6. Prefer existing safe repo libraries/APIs — no parallel client stacks.
7. Auth/scope gate consistency — real `required` mode, not mocked 401.
8. Do not hide 401/403 as offline/mock in new test paths.
9. Cookie name is `ots_access_token` (single constant).
10. Docs stay aligned (OPERATIONS / manual-test / SPECS).
11. Archive PB-037 with date + evidence.
12. Follow brainstorm → spec → this plan → build.
13. End with DRY/gap review.
14. Small testable slice; verify before claiming done.
15. UI journey: Sign in with SSO → work; **no** new “auth mode” product UI. Centered copy: **Sign in to see engagements** + button **Sign in with SSO**. Not “No engagements yet”. Not ghost cards.

**If a step would violate any rule → STOP and ask the human.**

Do **not** flip default `.env` / compose to `required`. Do **not** drop sessionStorage. Do **not** send the Next cookie to FastAPI (cross-origin); RSC copies it into `Authorization`.

---

## File map

| File | Role |
|------|------|
| `apps/web/lib/auth/auth-headers.ts` | `ACCESS_TOKEN_COOKIE`, `headersFromCookieToken`, `clientAuthHeaders` |
| `apps/web/lib/auth/session.ts` | `authHeaders()` delegates to `clientAuthHeaders` in browser; empty on server |
| `apps/web/lib/auth/server-auth-headers.ts` | RSC: `cookies()` → Bearer |
| `apps/web/lib/auth/auth-headers.test.ts` | Node tests for header builders |
| `apps/web/app/api/auth/token/route.ts` | Set cookie on successful token JSON |
| `apps/web/app/api/auth/logout/route.ts` | Clear cookie |
| `apps/web/lib/auth/oidc.ts` | `logout` POSTs `/api/auth/logout` |
| `apps/web/lib/api/backend.ts` | `apiFetch` / `apiDownload` await server vs client headers |
| `apps/web/lib/services/engagement-service.ts` | `withApiFallback` |
| `apps/web/lib/services/teleology-service.ts` | `withApiFallback` |
| `apps/web/lib/services/stream-service.ts` | `withApiFallback` |
| `apps/web/lib/services/review-service.ts` | `withApiFallback` on mock catch-alls |
| `apps/web/lib/services/process-service.ts` | Remaining mock `catch` → `withApiFallback` |
| `apps/web/components/engagements/engagement-list.tsx` | 401/403 centered SSO empty state |
| `apps/web/e2e/sso-required.spec.ts` | Unauth read + post-SSO real list |
| `docs/SPECS.md` | §3.1 one-line update |
| `docs/PRODUCT_BACKLOG.md` → `PRODUCT_ARCHIVE.md` | Archive PB-037 |

**Do not create:** auth-mode toggles, BFF proxy, second fetch client, Keycloak users.

---

### Task 1: Shared auth header builders + tests

**Files:**
- Create: `apps/web/lib/auth/auth-headers.ts`
- Create: `apps/web/lib/auth/auth-headers.test.ts`
- Modify: `apps/web/lib/auth/session.ts`

**Interfaces:**
- Produces:
  - `export const ACCESS_TOKEN_COOKIE = "ots_access_token"`
  - `export function headersFromCookieToken(token: string | undefined): Record<string, string>`
  - `export function clientAuthHeaders(): Record<string, string>` — current browser logic (Bearer if session, else demo `X-OTS-User-*`)
- Consumes: `getAuthSession`, demo identity helpers already in `session.ts`

- [ ] **Step 1: Write failing tests**

```typescript
// apps/web/lib/auth/auth-headers.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACCESS_TOKEN_COOKIE,
  headersFromCookieToken,
} from "./auth-headers";

test("cookie name is ots_access_token", () => {
  assert.equal(ACCESS_TOKEN_COOKIE, "ots_access_token");
});

test("headersFromCookieToken empty without token", () => {
  assert.deepEqual(headersFromCookieToken(undefined), {});
});

test("headersFromCookieToken sets Bearer", () => {
  assert.deepEqual(headersFromCookieToken("abc"), {
    Authorization: "Bearer abc",
  });
});
```

- [ ] **Step 2: Run tests — expect FAIL (module missing)**

```bash
cd apps/web && npx --yes tsx --test lib/auth/auth-headers.test.ts
```

Expected: `Cannot find module './auth-headers'`

- [ ] **Step 3: Implement `auth-headers.ts` and thin `authHeaders()`**

```typescript
// apps/web/lib/auth/auth-headers.ts
import {
  getAuthSession,
  // export demo getters if not already exported — add getDemoIdentity()
  // and getDemoFunctionUnits() in session.ts rather than duplicating state
} from "@/lib/auth/session";

export const ACCESS_TOKEN_COOKIE = "ots_access_token";

export function headersFromCookieToken(
  token: string | undefined,
): Record<string, string> {
  if (!token) {
    return {};
  }
  return { Authorization: `Bearer ${token}` };
}

export function clientAuthHeaders(): Record<string, string> {
  // Move the existing authHeaders() body here unchanged (session Bearer,
  // else X-OTS-User-Id/Name/Role + X-OTS-Function-Units).
  return {};
}
```

Circular import: **do not** import `session.ts` from `auth-headers.ts` if `session.ts` imports `auth-headers.ts`. Put **both** `clientAuthHeaders` and `headersFromCookieToken` in `session.ts` **or** move demo state accessors first.

Preferred layout (no cycle):

- `auth-headers.ts` holds `ACCESS_TOKEN_COOKIE` + `headersFromCookieToken` only (no session import).
- `session.ts` `authHeaders()`:
  - if `typeof window === "undefined"` return `{}` (no demo on server).
  - else existing demo/Bearer logic.

```typescript
// session.ts — replace authHeaders body
export function authHeaders(): Record<string, string> {
  if (typeof window === "undefined") {
    return {};
  }
  const session = getAuthSession();
  const headers: Record<string, string> = {};
  if (demoFunctionUnits.length > 0) {
    headers["X-OTS-Function-Units"] = demoFunctionUnits.join(",");
  }
  if (session) {
    headers.Authorization = `Bearer ${session.accessToken}`;
    return headers;
  }
  headers["X-OTS-User-Id"] = demoIdentity.id;
  headers["X-OTS-User-Name"] = demoIdentity.name;
  headers["X-OTS-User-Role"] = demoIdentity.role;
  return headers;
}

export { ACCESS_TOKEN_COOKIE, headersFromCookieToken } from "@/lib/auth/auth-headers";
```

- [ ] **Step 4: Re-run tests — expect PASS**

```bash
cd apps/web && npx --yes tsx --test lib/auth/auth-headers.test.ts
```

Expected: pass (3 tests).

- [ ] **Step 5: Commit**

```bash
git add apps/web/lib/auth/auth-headers.ts apps/web/lib/auth/auth-headers.test.ts apps/web/lib/auth/session.ts
git commit -m "$(cat <<'EOF'
feat(auth): omit demo identity headers on the server

EOF
)"
```

---

### Task 2: Set and clear `ots_access_token` cookie

**Files:**
- Modify: `apps/web/app/api/auth/token/route.ts`
- Create: `apps/web/app/api/auth/logout/route.ts`
- Modify: `apps/web/lib/auth/oidc.ts`

**Interfaces:**
- Consumes: `ACCESS_TOKEN_COOKIE` from `auth-headers.ts`
- Produces: successful token JSON still returned; `Set-Cookie` httpOnly SameSite=Lax Path=/ ; `Secure` iff `process.env.NODE_ENV === "production"`; `maxAge` = `expires_in` from Keycloak JSON. `POST /api/auth/logout` → 204 and maxAge 0.

- [ ] **Step 1: Extend token route**

Keep proxying the Keycloak body. After a successful response, parse JSON and set the cookie on the `NextResponse` (do not change the JSON body).

```typescript
import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE } from "@/lib/auth/auth-headers";

const ISSUER =
  process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER ??
  "http://localhost:8081/realms/ots";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const body = await request.text();
  const response = await fetch(`${ISSUER}/protocol/openid-connect/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  const text = await response.text();
  const next = new NextResponse(text, {
    status: response.status,
    headers: {
      "Content-Type":
        response.headers.get("Content-Type") ?? "application/json",
    },
  });
  if (response.ok) {
    try {
      const json = JSON.parse(text) as {
        access_token?: string;
        expires_in?: number;
      };
      if (json.access_token) {
        next.cookies.set(ACCESS_TOKEN_COOKIE, json.access_token, {
          httpOnly: true,
          sameSite: "lax",
          path: "/",
          secure: process.env.NODE_ENV === "production",
          maxAge: json.expires_in ?? 300,
        });
      }
    } catch {
      // keep raw body
    }
  }
  return next;
}
```

- [ ] **Step 2: Logout route**

```typescript
// apps/web/app/api/auth/logout/route.ts
import { NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE } from "@/lib/auth/auth-headers";

export async function POST(): Promise<NextResponse> {
  const next = new NextResponse(null, { status: 204 });
  next.cookies.set(ACCESS_TOKEN_COOKIE, "", {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: 0,
  });
  return next;
}
```

- [ ] **Step 3: Call logout route from `logout()`**

```typescript
export function logout(session: AuthSession | null): void {
  void fetch("/api/auth/logout", { method: "POST" });
  setAuthSession(null);
  if (session?.idToken) {
    const params = new URLSearchParams({
      id_token_hint: session.idToken,
      post_logout_redirect_uri: window.location.origin,
    });
    window.location.assign(
      `${ISSUER}/protocol/openid-connect/logout?${params.toString()}`,
    );
  }
}
```

- [ ] **Step 4: Sanity**

`completeLogin` already `fetch("/api/auth/token")` same-origin — cookie is set automatically. No callback change unless fetch needs `credentials: "include"` (same-origin default include).

- [ ] **Step 5: Commit**

```bash
git add apps/web/app/api/auth/token/route.ts apps/web/app/api/auth/logout/route.ts apps/web/lib/auth/oidc.ts
git commit -m "$(cat <<'EOF'
feat(auth): persist SSO access token in httpOnly cookie

EOF
)"
```

---

### Task 3: Server `apiFetch` uses cookie Bearer

**Files:**
- Create: `apps/web/lib/auth/server-auth-headers.ts`
- Modify: `apps/web/lib/api/backend.ts`

**Interfaces:**
- Consumes: `headersFromCookieToken`, `ACCESS_TOKEN_COOKIE`, `authHeaders()`
- Produces: `async function serverAuthHeaders(): Promise<Record<string, string>>`

- [ ] **Step 1: Server helper (dynamic `next/headers` so client bundles of `backend.ts` do not load it at module top level)**

```typescript
// apps/web/lib/auth/server-auth-headers.ts
import { ACCESS_TOKEN_COOKIE, headersFromCookieToken } from "@/lib/auth/auth-headers";

export async function serverAuthHeaders(): Promise<Record<string, string>> {
  const { cookies } = await import("next/headers");
  const token = (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value;
  return headersFromCookieToken(token);
}
```

- [ ] **Step 2: `backend.ts` resolve headers**

```typescript
async function resolveAuthHeaders(): Promise<Record<string, string>> {
  if (typeof window !== "undefined") {
    return authHeaders();
  }
  const { serverAuthHeaders } = await import("@/lib/auth/server-auth-headers");
  return serverAuthHeaders();
}
```

In `apiFetch` and `apiDownload`, `await resolveAuthHeaders()` and spread into `headers`. `apiFetch` is already `async`.

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/auth/server-auth-headers.ts apps/web/lib/api/backend.ts
git commit -m "$(cat <<'EOF'
feat(auth): send cookie Bearer from RSC apiFetch

EOF
)"
```

---

### Task 4: `withApiFallback` on remaining mock catch-alls

**Files:**
- Modify: `apps/web/lib/services/engagement-service.ts`
- Modify: `apps/web/lib/services/teleology-service.ts`
- Modify: `apps/web/lib/services/stream-service.ts`
- Modify: `apps/web/lib/services/review-service.ts` (`setStreamApproval` only — solutions `catch` that swallows to empty extras must **rethrow** 401/403: wrap `solutionsService.list*` in `withApiFallback` with fallback `[]` so 401 does not look like “no options”)
- Modify: `apps/web/lib/services/process-service.ts` (`load`, `saveXml`, `applySuggestion`, `dismissSuggestion`, `commentService.*`, `analyzeGaps`)

**Interfaces:**
- Consumes: `withApiFallback` from `@/lib/api/with-api-fallback` (already rethrows 401/403)

- [ ] **Step 1: Pattern (use for every mock catch-all)**

```typescript
import { withApiFallback } from "@/lib/api/with-api-fallback";

async list(): Promise<Engagement[]> {
  return withApiFallback(
    () => apiFetch<Engagement[]>("/api/v1/engagements"),
    () => getEngagementsSnapshot(),
  );
}
```

- [ ] **Step 2: Convert `engagement-service` all methods** (`list`, `get`, `create`, `getProgress`, `delete`)

- [ ] **Step 3: Convert `teleology-service` and `stream-service` the same way**

- [ ] **Step 4: Convert process/comment/gaps leftover `try/catch` that return mock store data**

- [ ] **Step 5: `rg` gate**

```bash
rg -n "catch \{[\s\S]{0,200}(getEngagementsSnapshot|getEngagementById|addEngagement|loadBaselineForStream|getTeleology|updateStreamApprovalStatus|loadProcessState|saveBpmnXml|listProcessComments|addProcessComment|analyzeProcessGaps)" apps/web/lib/services
```

Expected: no remaining swallow-all that returns those mocks without `withApiFallback`.

- [ ] **Step 6: Commit**

```bash
git add apps/web/lib/services
git commit -m "$(cat <<'EOF'
fix(web): stop treating 401/403 as mock-offline in services

EOF
)"
```

---

### Task 5: Centered SSO empty state on engagements list

**Files:**
- Modify: `apps/web/components/engagements/engagement-list.tsx`

**Interfaces:**
- Consumes: `BackendApiError` from `@/lib/api/backend`; `useRole().signIn` (same as header SSO — do **not** invent a new login helper)

- [ ] **Step 1: Track auth failure separately from empty list**

On `engagementService.list()`: if `BackendApiError` with status 401 or 403, set `authRequired = true` and do not use mock data. Other errors: keep current empty list / loading behavior (do not paint Acme fixture).

Centered block (empty-state A):

- Title: `Sign in to see engagements`
- Subtitle: `This workspace requires SSO.`
- Button: `Sign in with SSO` → `signIn()` from `useRole()`

Do **not** show “No engagements yet” for this state. Do **not** show `CreateEngagementDialog` until authenticated (hide create on `authRequired`).

- [ ] **Step 2: Commit**

```bash
git add apps/web/components/engagements/engagement-list.tsx
git commit -m "$(cat <<'EOF'
feat(web): prompt SSO when required-mode engagement list is 401

EOF
)"
```

---

### Task 6: `sso-required` E2E for unauth read

**Files:**
- Modify: `apps/web/e2e/sso-required.spec.ts`

**Interfaces:**
- Consumes: `loginViaKeycloak`, `isKeycloakUp`, `REQUIRED_WEB` from `./lib/keycloak`

- [ ] **Step 1: Add tests**

```typescript
test("unauthenticated engagements UI does not show mock list", async ({
  page,
  request,
}) => {
  test.skip(!keycloakAvailable, "Keycloak not running on :8081");
  await page.goto("/engagements");
  await expect(page.getByRole("button", { name: /sign in with sso/i })).toBeVisible();
  await expect(
    page.getByText("Sign in to see engagements"),
  ).toBeVisible();
  await expect(page.getByText("Acme Corp")).toHaveCount(0);
  await expect(
    page.getByText("Digital transformation — Phase 1"),
  ).toHaveCount(0);
});

test("after SSO, engagements list is not mock Acme", async ({ page, request }) => {
  test.skip(!keycloakAvailable, "Keycloak not running on :8081");
  await loginViaKeycloak(page, {
    username: "alex",
    password: "alex",
    expectHeaderName: /Alex Morgan/i,
  });
  await expect(page.getByText("Acme Corp")).toHaveCount(0);
});
```

If `page.goto("/engagements")` hits the centered prompt before Keycloak, the existing mutation test still logs in first — keep it.

- [ ] **Step 2: Run**

```bash
cd apps/web && npx playwright test --project=sso-required
```

Expected: all `sso-required` tests pass (previous 3 + 2 new). After Playwright, if `tsconfig.json` dirty: `git checkout -- apps/web/tsconfig.json`.

- [ ] **Step 3: Sanity default SSO**

```bash
cd apps/web && npx playwright test --project=chromium e2e/sso-login.spec.ts
```

Expected: 2 passed/skipped as today.

- [ ] **Step 4: Commit**

```bash
git add apps/web/e2e/sso-required.spec.ts
git commit -m "$(cat <<'EOF'
test(e2e): required-mode unauth engagements is not mock data

EOF
)"
```

---

### Task 7: Docs + archive PB-037

**Files:**
- Modify: `docs/SPECS.md` §3.1 service-boundary sentence
- Modify: `docs/OPERATIONS.md` §6.1 (one clause: unauth required UI covered)
- Modify: `docs/manual-test-script.md` §6.1 or §6.2 one line
- Modify: `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`
- Modify: spec done-when checkboxes

- [ ] **Step 1: SPECS §3.1**

Replace the service-boundary line with: `lib/api/*` talks to FastAPI (no mock). `lib/services/*` is fetch-first with in-memory fallback for **offline/5xx only** (`withApiFallback` rethrows 401/403). RSC sends Bearer from httpOnly `ots_access_token`; logged-out **client** still sends demo `X-OTS-User-*` for optional mode.

- [ ] **Step 2: Archive PB-037 dated 2026-08-25** with evidence: spec path, cookie name, `engagement-list` empty state, `e2e/sso-required.spec.ts`. Suggested next stays **PB-001**.

- [ ] **Step 3: DRY scan**

```bash
rg -n "ots_access_token" apps/web
rg -n "getEngagementsSnapshot" apps/web/lib/services
```

Expected: cookie string only via `ACCESS_TOKEN_COOKIE`. Snapshot only inside `withApiFallback` fallbacks.

- [ ] **Step 4: Commit**

```bash
git add docs/SPECS.md docs/OPERATIONS.md docs/manual-test-script.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md docs/superpowers/specs/2026-08-25-required-mode-ui-auth-reads-design.md
git commit -m "$(cat <<'EOF'
docs: archive PB-037 required-mode UI auth reads

EOF
)"
```

---

## Spec coverage self-review

| Spec item | Task |
|-----------|------|
| 401/403 never mock | 4 |
| RSC no demo headers | 1, 3 |
| Cookie Bearer after SSO | 2, 3 |
| Centered SSO empty state A | 5 |
| E2E unauth + post-SSO | 6 |
| Optional client demo headers | 1 (`authHeaders` in browser) |
| Docs + archive | 7 |
| No default auth flip | all |

## Placeholder scan

None — cookie name, copy, ports, commands concrete.

## Type consistency

`ACCESS_TOKEN_COOKIE`, `headersFromCookieToken`, `serverAuthHeaders`, `withApiFallback`, `BackendApiError` used with the same names across tasks.
