import assert from "node:assert/strict";
import { test } from "node:test";

import { apiDownload, apiFetch, BackendApiError } from "@/lib/api/backend";
import { setAuthSession, type AuthSession } from "@/lib/auth/session";

class MemoryStorage implements Storage {
  private readonly store = new Map<string, string>();

  get length(): number {
    return this.store.size;
  }

  clear(): void {
    this.store.clear();
  }

  getItem(key: string): string | null {
    return this.store.get(key) ?? null;
  }

  key(index: number): string | null {
    return Array.from(this.store.keys())[index] ?? null;
  }

  removeItem(key: string): void {
    this.store.delete(key);
  }

  setItem(key: string, value: string): void {
    this.store.set(key, value);
  }
}

function base64UrlEncode(value: string): string {
  return Buffer.from(value, "utf8")
    .toString("base64")
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function createAccessToken(claims: Record<string, unknown>): string {
  const header = base64UrlEncode(JSON.stringify({ alg: "none", typ: "JWT" }));
  const payload = base64UrlEncode(JSON.stringify(claims));
  return `${header}.${payload}.signature`;
}

function buildSession(overrides: Partial<AuthSession> = {}): AuthSession {
  return {
    accessToken: "stale-access-token",
    idToken: "old-id-token",
    expiresAt: Date.now() + 60_000,
    sub: "user-1",
    name: "Alex",
    role: "consultant",
    ...overrides,
  };
}

function installWindow(): () => void {
  const originalWindow = globalThis.window;
  const windowStub = {
    sessionStorage: new MemoryStorage(),
  } as unknown as Window & typeof globalThis;

  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: windowStub,
  });

  return () => {
    if (originalWindow === undefined) {
      Reflect.deleteProperty(globalThis, "window");
      return;
    }

    Object.defineProperty(globalThis, "window", {
      configurable: true,
      value: originalWindow,
    });
  };
}

function installFetch(
  implementation: typeof globalThis.fetch,
): () => void {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = implementation;
  return () => {
    globalThis.fetch = originalFetch;
  };
}

test("apiFetch retries once on client 401 after refresh", async () => {
  const restoreWindow = installWindow();
  const originalNow = Date.now;
  Date.now = () => 1_000;
  setAuthSession(buildSession());

  const requests: Array<{ input: string; authorization: string | null }> = [];
  const restoredFetch = installFetch(async (input, init) => {
    const url = String(input);
    if (url === "/api/auth/refresh") {
      return new Response(
        JSON.stringify({
          access_token: createAccessToken({
            sub: "user-1",
            preferred_username: "alex",
            realm_access: { roles: ["consultant"] },
          }),
          expires_in: 120,
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      );
    }

    const headers = new Headers(init?.headers);
    requests.push({
      input: url,
      authorization: headers.get("Authorization"),
    });
    assert.equal(headers.has("x-ots-refreshed-access"), false);

    if (requests.length === 1) {
      return new Response(JSON.stringify({ detail: "Unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    }

    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });

  try {
    const result = await apiFetch<{ ok: boolean }>("/api/v1/test");

    assert.deepEqual(result, { ok: true });
    assert.deepEqual(requests, [
      {
        input: "http://localhost:8000/api/v1/test",
        authorization: "Bearer stale-access-token",
      },
      {
        input: "http://localhost:8000/api/v1/test",
        authorization: /^Bearer .+/u.test(requests[1]?.authorization ?? "")
          ? requests[1]?.authorization ?? null
          : null,
      },
    ]);
    assert.notEqual(requests[1]?.authorization, "Bearer stale-access-token");
  } finally {
    setAuthSession(null);
    Date.now = originalNow;
    restoredFetch();
    restoreWindow();
  }
});

test("apiDownload retries once on client 401 after refresh", async () => {
  const restoreWindow = installWindow();
  const originalNow = Date.now;
  Date.now = () => 1_000;
  setAuthSession(buildSession());

  let apiCalls = 0;
  let refreshCalls = 0;
  const restoredFetch = installFetch(async (input, init) => {
    const url = String(input);
    if (url === "/api/auth/refresh") {
      refreshCalls += 1;
      return new Response(
        JSON.stringify({
          access_token: createAccessToken({
            sub: "user-1",
            preferred_username: "alex",
            realm_access: { roles: ["consultant"] },
          }),
          expires_in: 120,
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      );
    }

    apiCalls += 1;
    const headers = new Headers(init?.headers);
    if (apiCalls === 1) {
      assert.equal(headers.get("Authorization"), "Bearer stale-access-token");
      return new Response(JSON.stringify({ detail: "Unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    }

    assert.notEqual(headers.get("Authorization"), "Bearer stale-access-token");
    return new Response("file-data", { status: 200 });
  });

  try {
    const result = await apiDownload("/api/v1/export");

    assert.equal(await result.text(), "file-data");
    assert.equal(apiCalls, 2);
    assert.equal(refreshCalls, 1);
  } finally {
    setAuthSession(null);
    Date.now = originalNow;
    restoredFetch();
    restoreWindow();
  }
});

test("apiFetch throws original 401 when refresh fails", async () => {
  const restoreWindow = installWindow();
  setAuthSession(buildSession());

  let apiCalls = 0;
  let refreshCalls = 0;
  const restoredFetch = installFetch(async (input) => {
    const url = String(input);
    if (url === "/api/auth/refresh") {
      refreshCalls += 1;
      return new Response("nope", { status: 401 });
    }

    apiCalls += 1;
    return new Response(JSON.stringify({ detail: "Unauthorized" }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });
  });

  try {
    await assert.rejects(
      () => apiFetch("/api/v1/fail"),
      (error: unknown) =>
        error instanceof BackendApiError &&
        error.status === 401 &&
        error.message === "Unauthorized",
    );
    assert.equal(apiCalls, 1);
    assert.equal(refreshCalls, 1);
  } finally {
    setAuthSession(null);
    restoredFetch();
    restoreWindow();
  }
});
