import assert from "node:assert/strict";
import { test } from "node:test";
import {
  msUntilSessionRefresh,
  refreshSession,
} from "./refresh-session";
import {
  getAuthSession,
  setAuthSession,
  type AuthSession,
} from "./session";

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

function buildSession(overrides: Partial<AuthSession> = {}): AuthSession {
  return {
    accessToken: "access-token",
    idToken: "old-id-token",
    expiresAt: 60_000,
    sub: "user-1",
    name: "Alex",
    role: "consultant",
    ...overrides,
  };
}

test("msUntilSessionRefresh clamps refresh lead time", () => {
  const session = buildSession({ expiresAt: 40_000 });

  assert.equal(msUntilSessionRefresh(session, 10_000), 15_000);
  assert.equal(msUntilSessionRefresh(session, 35_500), 0);
});

test("refreshSession shares in-flight request and preserves prior id token", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  const originalNow = Date.now;
  Date.now = () => 1_000;
  setAuthSession(buildSession());

  let releaseFetch = (): void => assert.fail("the fetch gate was not armed");
  const fetchGate = new Promise<void>((resolve) => {
    releaseFetch = resolve;
  });

  let fetchCalls = 0;
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    fetchCalls += 1;
    assert.equal(input, "/api/auth/refresh");
    assert.deepEqual(init, { method: "POST" });

    await fetchGate;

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
  };

  try {
    const first = refreshSession();
    const second = refreshSession();

    assert.equal(fetchCalls, 1);
    releaseFetch();

    const [firstResult, secondResult] = await Promise.all([first, second]);

    assert.equal(fetchCalls, 1);
    assert.deepEqual(firstResult, secondResult);
    assert.equal(firstResult?.idToken, "old-id-token");
    assert.equal(getAuthSession()?.accessToken, firstResult?.accessToken);

    await refreshSession();
    assert.equal(fetchCalls, 2);
  } finally {
    setAuthSession(null);
    Date.now = originalNow;
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

test("refreshSession does not restore session after overlapping setAuthSession(null)", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  const originalNow = Date.now;
  Date.now = () => 1_000;
  setAuthSession(buildSession());

  let releaseFetch = (): void => assert.fail("the fetch gate was not armed");
  const fetchGate = new Promise<void>((resolve) => {
    releaseFetch = resolve;
  });

  globalThis.fetch = async () => {
    await fetchGate;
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
  };

  try {
    const pending = refreshSession();
    setAuthSession(null);
    assert.equal(getAuthSession(), null);
    releaseFetch();

    const result = await pending;

    assert.equal(result, null);
    assert.equal(getAuthSession(), null);
  } finally {
    setAuthSession(null);
    Date.now = originalNow;
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

test("refreshSession clears session on failed refresh", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  setAuthSession(buildSession());

  globalThis.fetch = async () =>
    new Response("nope", {
      status: 401,
    });

  try {
    const result = await refreshSession();

    assert.equal(result, null);
    assert.equal(getAuthSession(), null);
  } finally {
    setAuthSession(null);
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});
