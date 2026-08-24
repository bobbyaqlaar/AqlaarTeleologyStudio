# SSO-required mode E2E — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Automate proof that `OTS_AUTH_MODE=required` rejects tokenless mutations (401) and accepts alex Bearer / SSO UI mutations (200), without breaking the default optional E2E suite.

**Architecture:** Keep default Playwright on web `:3100` + API `:8000`. Add project `sso-required` with API `:8001` (`required` + OIDC issuer) and a **second** Next dev on `:3101` with `NEXT_PUBLIC_OTS_API_URL=http://localhost:8001` so UI SSO hits the required API. Shared e2e helpers for Keycloak password-grant + SSO login UI (no product chrome).

**Tech Stack:** Playwright, Next.js (`NEXT_PUBLIC_OTS_API_URL`), FastAPI auth modes, Keycloak `ots-web` password-grant.

**Spec:** `docs/superpowers/specs/2026-08-23-sso-required-e2e-design.md`

## Global Constraints — 15 rules (no exceptions)

1. No redundant code, files, or docs at slice end.  
2. No copy-paste functions (even renamed) — shared library.  
3. Before new function: search existing helpers; reuse/extend.  
4. Prefer one parameterized helper over near-duplicates.  
5. Clean dead imports / unused exports / obsolete docs when finishing.  
6. Prefer existing safe repo libraries/APIs — no parallel client stacks.  
7. Auth/scope gate consistency — use real `required` mode, not mocked 401.  
8. Do not hide 401/403 as offline/mock in new test paths.  
9. Single source of truth for constants (issuer URL, ports, client id) in e2e helpers.  
10. Docs stay aligned (OPERATIONS / manual-test / SPECS).  
11. Backlog: archive PB-034 with date + evidence.  
12. Follow brainstorm → spec → this plan → build.  
13. End with review for repeats / gaps / redundancy.  
14. Small testable slice; verify before claiming done.  
15. **UI journey stays intuitive** — Sign in with SSO → normal work; **no** new “auth mode” product UI.

**If a step would violate any rule → STOP and ask the human.**

### Confirmation gate — **LOCKED 2026-08-23**

Human confirmed: second Next on **`:3101`** with `NEXT_PUBLIC_OTS_API_URL=http://localhost:8001` for project `sso-required` only. Default suite stays `:3100`→`:8000`. Same app binary — env only. Not a second product UI.

### Progress (2026-08-24)

- [x] **Task 1** — `e2e/lib/keycloak.ts` + refactor `sso-login.spec.ts` (`98a68af`)
- [x] **Task 2** — dual stack + API A tests  
- [x] **Task 3** — UI B  
- [x] **Task 4** — docs + archive  

Handoff: `docs/superpowers/handoffs/2026-08-24-pb-034.md`

---

## File map

| File | Role |
|------|------|
| `apps/web/e2e/lib/keycloak.ts` | Shared: issuer URL, `isKeycloakUp`, `getPasswordToken`, `loginViaKeycloak(page, user)` |
| `apps/web/e2e/sso-login.spec.ts` | Refactor to use `loginViaKeycloak` / `isKeycloakUp` (DRY; behavior unchanged) |
| `apps/web/e2e/sso-required.spec.ts` | Project-scoped A (API 401/200) + B (UI SSO + mutation) |
| `apps/web/playwright.config.ts` | webServers for :8001 API + :3101 Next; project `sso-required` |
| `docs/OPERATIONS.md` | §6.1 note :8001 / :3101 / `sso-required` |
| `docs/manual-test-script.md` | §6.2 point to automated coverage |
| `docs/SPECS.md` | One line if auth E2E mentioned |
| `docs/PRODUCT_BACKLOG.md` → `PRODUCT_ARCHIVE.md` | Archive PB-034 |

**Do not create:** new product pages, auth-mode toggles, duplicate fetch clients, second Keycloak realm.

---

### Task 1: Shared Keycloak e2e helpers + refactor `sso-login`

**Files:**
- Create: `apps/web/e2e/lib/keycloak.ts`
- Modify: `apps/web/e2e/sso-login.spec.ts`

**Interfaces:**
- Produces:
  - `KEYCLOAK_ISSUER = "http://localhost:8081/realms/ots"`
  - `KEYCLOAK_CLIENT_ID = "ots-web"`
  - `async function isKeycloakUp(request: APIRequestContext): Promise<boolean>`
  - `async function getPasswordToken(opts: { username: string; password: string }): Promise<string>`
  - `async function loginViaKeycloak(page: Page, opts: { username: string; password: string; expectHeaderName: RegExp }): Promise<void>` — opens engagements → Sign in with SSO → fills Keycloak → waits for `/engagements` + header name
- Consumes: Playwright `Page`, `APIRequestContext`

- [ ] **Step 1: Write helper module (no new product code)**

```typescript
// apps/web/e2e/lib/keycloak.ts
import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const KEYCLOAK_ISSUER = "http://localhost:8081/realms/ots";
export const KEYCLOAK_CLIENT_ID = "ots-web";

export async function isKeycloakUp(request: APIRequestContext): Promise<boolean> {
  try {
    const response = await request.get(
      `${KEYCLOAK_ISSUER}/.well-known/openid-configuration`,
    );
    return response.ok();
  } catch {
    return false;
  }
}

export async function getPasswordToken(opts: {
  username: string;
  password: string;
}): Promise<string> {
  const body = new URLSearchParams({
    grant_type: "password",
    client_id: KEYCLOAK_CLIENT_ID,
    username: opts.username,
    password: opts.password,
  });
  const response = await fetch(
    `${KEYCLOAK_ISSUER}/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    },
  );
  if (!response.ok) {
    throw new Error(`token grant failed: ${response.status}`);
  }
  const json = (await response.json()) as { access_token: string };
  return json.access_token;
}

export async function loginViaKeycloak(
  page: Page,
  opts: { username: string; password: string; expectHeaderName: RegExp },
): Promise<void> {
  await page.goto("/engagements");
  await page.getByRole("button", { name: /consultant/i }).click();
  await page.getByRole("menuitem", { name: "Sign in with SSO" }).click();
  await expect(page).toHaveURL(/localhost:8081\/realms\/ots/);
  await page.locator("#username").fill(opts.username);
  await page.locator("#password").fill(opts.password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/auth\/callback/, { timeout: 15_000 });
  await expect(page).toHaveURL(/\/engagements/, { timeout: 30_000 });
  await expect(page.getByRole("button", { name: opts.expectHeaderName })).toBeVisible();
}
```

- [ ] **Step 2: Refactor `sso-login.spec.ts` to use helpers only**

Replace inline Keycloak URL / fill / skip with imports from `./lib/keycloak`. Keep both tests (alex + jordan). No behavior change.

- [ ] **Step 3: Run existing SSO tests**

```bash
cd apps/web && npx playwright test e2e/sso-login.spec.ts
```

Expected: skip if Keycloak down; else both pass (same as before).

- [ ] **Step 4: Commit**

```bash
git add apps/web/e2e/lib/keycloak.ts apps/web/e2e/sso-login.spec.ts
git commit -m "$(cat <<'EOF'
test(e2e): extract shared Keycloak login/token helpers

EOF
)"
```

---

### Task 2: Playwright dual stack + project `sso-required` (API A)

**Files:**
- Modify: `apps/web/playwright.config.ts`
- Create: `apps/web/e2e/sso-required.spec.ts` (API tests first; UI in Task 3)

**Interfaces:**
- Consumes: `getPasswordToken`, `isKeycloakUp` from Task 1
- Constants (single place in spec file or keycloak.ts):
  - `REQUIRED_API = "http://localhost:8001"`
  - Demo engagement id from existing seed if stable: prefer **create engagement via API with Bearer** then PATCH approval (same DB as :8000 — **both APIs share Postgres**). That is correct: same DB, different auth mode processes.

**Confirmation already assumed:** second Next `:3101` + API `:8001` webServers always started alongside defaults (reuseExistingServer where safe).

- [ ] **Step 1: Extend `playwright.config.ts`**

Keep existing web `:3100` + API `:8000`. Add:

1. API webServer command identical to existing but `--port 8001` and env:
   - `OTS_AUTH_MODE=required`
   - `OTS_OIDC_ISSUER=http://localhost:8081/realms/ots`
   - same DB/Fuseki/baseline env as :8000
   - `url: "http://localhost:8001/api/v1/engagements"`
2. Next webServer: `npm run dev -- -p 3101` with env `NEXT_PUBLIC_OTS_API_URL=http://localhost:8001`, `url: http://localhost:3101`
3. Projects:

```typescript
projects: [
  { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  {
    name: "sso-required",
    testMatch: /sso-required\.spec\.ts/,
    use: { ...devices["Desktop Chrome"], baseURL: "http://localhost:3101" },
  },
],
```

Ensure default `chromium` project **excludes** `sso-required.spec.ts` via `testIgnore: /sso-required\.spec\.ts/` so A/B do not run twice.

- [ ] **Step 2: Write failing API tests in `sso-required.spec.ts`**

```typescript
import { expect, test } from "@playwright/test";
import { getPasswordToken, isKeycloakUp } from "./lib/keycloak";

const REQUIRED_API = "http://localhost:8001";

test.describe("SSO required API", () => {
  test.beforeAll(async ({ request }) => {
    test.skip(!(await isKeycloakUp(request)), "Keycloak not running on :8081");
  });

  test("tokenless mutation → 401", async ({ request }) => {
    const eng = await createEngagementWithToken(request); // helper below using token
    const res = await request.patch(
      `${REQUIRED_API}/api/v1/engagements/${eng}/streams/o2c/approval`,
      {
        headers: { "Content-Type": "application/json" },
        data: { approvalStatus: "in_review" },
      },
    );
    expect(res.status()).toBe(401);
  });

  test("alex bearer mutation → 200", async ({ request }) => {
    const token = await getPasswordToken({ username: "alex", password: "alex" });
    const eng = await createEngagementWithToken(request, token);
    // load baseline o2c if approval requires loaded stream — mirror manual-test / existing e2e
    await request.post(
      `${REQUIRED_API}/api/v1/engagements/${eng}/streams/o2c/load-baseline`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    const res = await request.patch(
      `${REQUIRED_API}/api/v1/engagements/${eng}/streams/o2c/approval`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        data: { approvalStatus: "in_review" },
      },
    );
    expect(res.status()).toBe(200);
  });
});
```

Implement `createEngagementWithToken` **in this file only if &lt;15 lines**; else add `apps/web/e2e/lib/api.ts` with parameterized `apiUrl` — **do not** copy `p0-scope-gates` createEngagement blindly (rule 2). Prefer:

```typescript
// apps/web/e2e/lib/api.ts
export async function createEngagement(
  request: APIRequestContext,
  opts: { apiBase: string; headers: Record<string, string>; name?: string },
): Promise<string> { ... }
```

If extracting, optionally refactor `p0-scope-gates` to use it **only if** the refactor is mechanical and shrinks lines (rule 4/5). If refactor risks scope creep, leave p0 alone and put create helper in `e2e/lib/api.ts` used by sso-required only — still one shared place for future.

- [ ] **Step 3: Run API subset**

```bash
cd apps/web && npx playwright test --project=sso-required e2e/sso-required.spec.ts
```

Expected: API tests pass with Keycloak + compose up.

- [ ] **Step 4: Sanity — default project ignores sso-required**

```bash
cd apps/web && npx playwright test --project=chromium e2e/sso-login.spec.ts
```

Expected: still uses :3100; passes/skips as before.

- [ ] **Step 5: Commit**

```bash
git add apps/web/playwright.config.ts apps/web/e2e/sso-required.spec.ts apps/web/e2e/lib/api.ts
git commit -m "$(cat <<'EOF'
test(e2e): add sso-required project with required-mode API checks

EOF
)"
```

---

### Task 3: UI journey B under required API

**Files:**
- Modify: `apps/web/e2e/sso-required.spec.ts`

**Interfaces:**
- Consumes: `loginViaKeycloak`, `REQUIRED` stack via `baseURL` :3101
- UI mutation: **existing journey only** — after SSO, create/open engagement path already used in consultant-flow **or** submit stream for review from engagement UI if that control exists. Prefer the lightest path that issues a mutating `fetch` to `:8001` with Bearer from SSO session.

**Rule 15:** No new buttons/labels about “required mode”. Journey = Sign in with SSO → normal consultant action.

- [ ] **Step 1: Discover lightest existing UI mutation**

Read `consultant-flow.spec.ts` / engagement dashboard for an action that PATCHes/POSTs (e.g. load baseline, save teleology, submit review). Pick one that:
- Works for alex consultant
- Does not need LLM
- Asserts visible success

Document chosen selector path in the test comment (one line).

- [ ] **Step 2: Add UI test**

```typescript
test("SSO UI: alex signs in and mutation succeeds against required API", async ({
  page,
  request,
}) => {
  test.skip(!(await isKeycloakUp(request)), "Keycloak not running on :8081");
  await loginViaKeycloak(page, {
    username: "alex",
    password: "alex",
    expectHeaderName: /Alex Morgan/i,
  });
  // … existing journey steps …
  // Assert success UI; optionally:
  // page.on('response') filter api host 8001 status 200 for the mutation
});
```

- [ ] **Step 3: Run full sso-required project**

```bash
cd apps/web && npx playwright test --project=sso-required
```

Expected: A + B pass (Keycloak up).

- [ ] **Step 4: Commit**

```bash
git add apps/web/e2e/sso-required.spec.ts
git commit -m "$(cat <<'EOF'
test(e2e): SSO UI mutation against required-mode API

EOF
)"
```

---

### Task 4: Docs + archive PB-034 + DRY review pass

**Files:**
- Modify: `docs/OPERATIONS.md`, `docs/manual-test-script.md`, `docs/SPECS.md` (one line if needed)
- Modify: `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`

- [x] **Step 1: OPERATIONS §6.1**

Add that Playwright also starts required API **:8001** and web **:3101** for project `sso-required`; list spec `sso-required` beside existing names. Prerequisites still include Keycloak.

- [x] **Step 2: manual-test §6.2**

Note automated coverage: `npx playwright test --project=sso-required`. Keep curl as optional manual.

- [x] **Step 3: Archive PB-034**

Remove from backlog; archive with date **2026-08-23** (or run date), evidence: spec path, `e2e/sso-required.spec.ts`, `e2e/lib/keycloak.ts`, playwright project `sso-required`. Update Suggested next → PB-001 only (and P3 items unchanged).

- [x] **Step 4: Rule-13 DRY/gap scan (mandatory)**

```bash
rg -n "localhost:8081/realms/ots|grant_type=password|Sign in with SSO" apps/web/e2e
rg -n "OTS_AUTH_MODE=required" apps/web docs
```

Expected: issuer/login/token only via `e2e/lib/keycloak.ts` (plus docs examples). No duplicate login blobs in specs.

- [x] **Step 5: Commit**

```bash
git add docs/OPERATIONS.md docs/manual-test-script.md docs/SPECS.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md
git commit -m "$(cat <<'EOF'
docs: archive PB-034 SSO-required E2E

EOF
)"
```

---

## Spec coverage self-review

| Spec item | Task |
|-----------|------|
| API 401 / Bearer 200 on required | 2 |
| UI SSO + mutation | 3 |
| Dual port isolation | 2 |
| Shared Keycloak helpers | 1 |
| Refactor sso-login DRY | 1 |
| Docs + archive | 4 |
| No default auth flip | all |
| Rule 15 no new UI chrome | 3 |

## Placeholder scan

None — ports, helpers, and commands concrete. UI mutation selectors deferred to Task 3 Step 1 discovery (existing journey only).

## Type consistency

- `KEYCLOAK_ISSUER`, `getPasswordToken`, `loginViaKeycloak`, `REQUIRED_API` / `:8001` / `:3101` used consistently.
- `NEXT_PUBLIC_OTS_API_URL` only mechanism for web→API (rule 6).
